"""Tests hors réseau de la subdivision WFS (CA04.5E)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import acquerir_ca04_clavieres_reperes as wfs

def response(ids, matched=None):
    attr="" if matched is None else f' numberMatched="{matched}"'
    body="".join(f'<gml:featureMember><p:pt fid="{i}"><p:value>{i}</p:value></p:pt></gml:featureMember>' for i in ids)
    raw=(f'<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs" xmlns:gml="http://www.opengis.net/gml" xmlns:p="urn:test"{attr}>'+body+'</wfs:FeatureCollection>').encode()
    return raw,{"bytes":len(raw)}

class TestSubdivision(unittest.TestCase):
    def run_layer(self,side_effect):
        entry={}
        with tempfile.TemporaryDirectory() as tmp, patch.object(wfs,"fetch",side_effect=side_effect) as mock:
            wfs.acquire_layer("https://example.invalid","1.0.0","pt",(0,0,10,5),["east","north"],3,Path(tmp),"test",entry)
            self.assertTrue(all(c.args[1]["maxFeatures"]=="3" for c in mock.call_args_list))
        return entry

    def test_saturated_parent_excluded_and_duplicates_removed(self):
        result=self.run_layer([response(["a","b","c"]),response(["a","b"]),response(["b","d"])])
        self.assertEqual(result["feature_count"],3)
        self.assertEqual(result["leaf_feature_count"],4)
        self.assertEqual(result["duplicates_removed"],1)
        self.assertEqual(result["request_count"],3)

    def test_unsaturated(self):
        result=self.run_layer([response(["a","b"],2)])
        self.assertEqual(result["feature_count"],2)
        self.assertEqual(result["request_count"],1)

    def test_matching_total_triggers_split_even_below_limit(self):
        result=self.run_layer([response(["a"],2),response(["a"]),response(["b"])])
        self.assertEqual(result["feature_count"],2)

    def test_missing_identifier_fails(self):
        raw=b'<FeatureCollection xmlns:gml="http://www.opengis.net/gml"><gml:featureMember><pt/></gml:featureMember></FeatureCollection>'
        with self.assertRaisesRegex(ValueError,"Identifiant source"):
            self.run_layer([(raw,{})])

    def test_conflicting_duplicates_fail(self):
        raw,info=response(["b"])
        changed=raw.replace(b"<p:value>b</p:value>",b"<p:value>changed</p:value>")
        with self.assertRaisesRegex(ValueError,"contenu divergent"):
            self.run_layer([response(["a","b","c"]),response(["b"]),(changed,info)])

    def test_depth_limit_fails(self):
        with patch.object(wfs,"MAX_DEPTH",0),self.assertRaisesRegex(ValueError,"Profondeur maximale"):
            self.run_layer([response(["a","b","c"])])

if __name__=="__main__":
    unittest.main()
