"""Garance : contrat d'export et rétrocompatibilité OOXML (fixtures sans maître privé)."""
import copy
import os
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET

from scripts import export_organismes as export

PREFIX = 'https://rdf.archives-nationales.culture.gouv.fr/agent/'
NS = export.MAIN
REL = export.REL


def fixture(path, columns=(False, False), values=(None, None), orphan=False):
    """Petit paquet OOXML limité aux parties lues par parse_workbook."""
    wb = ET.Element(f'{{{NS}}}workbook')
    sheets = ET.SubElement(wb, f'{{{NS}}}sheets')
    rels = ET.Element('Relationships')
    with zipfile.ZipFile(path, 'w') as z:
        for index, name in enumerate(export.CORE, 1):
            rid = f'rId{index}'
            ET.SubElement(sheets, f'{{{NS}}}sheet', {
                'name':name, 'sheetId':str(index), f'{{{REL}}}id':rid})
            ET.SubElement(rels, 'Relationship', {
                'Id':rid, 'Target':f'worksheets/sheet{index}.xml'})
            ws = ET.Element(f'{{{NS}}}worksheet')
            data = ET.SubElement(ws, f'{{{NS}}}sheetData')
            if name in ('Organismes','Services'):
                kind = 0 if name == 'Organismes' else 1
                header = [('organisme_id','service_id')[kind], 'nom_normalise',
                          'affichage_catalogue', 'secteur_institutionnel',
                          'echelon_institutionnel', 'statut_validation']
                record = [('ORG-0001','SER-0001')[kind], 'Test', 'inclure',
                          'public', 'national', 'valide']
                if columns[kind]:
                    header += ['identifiant_garance']
                    record += [values[kind]]
                rows = [header, record]
                if orphan and kind == 1:
                    rows += [[None]*6+[PREFIX+'099999']]
            else:
                rows = [['fixture']]
            for rn, row in enumerate(rows, 1):
                r = ET.SubElement(data, f'{{{NS}}}row', {'r':str(rn)})
                for cn, value in enumerate(row):
                    if value is None:
                        continue
                    cell = ET.SubElement(r, f'{{{NS}}}c', {
                        'r':f'{chr(65+cn)}{rn}', 't':'inlineStr'})
                    text = ET.SubElement(ET.SubElement(cell, f'{{{NS}}}is'), f'{{{NS}}}t')
                    text.text = value
            z.writestr(f'xl/worksheets/sheet{index}.xml', ET.tostring(ws))
        z.writestr('xl/workbook.xml', ET.tostring(wb))
        z.writestr('xl/_rels/workbook.xml.rels', ET.tostring(rels))


class GaranceExport(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, {'SOURCE_DATE_EPOCH':'1796256000'})
        env.start()
        self.addCleanup(env.stop)

    def build(self, columns=(False,False), values=(None,None), orphan=False):
        path = self.root / 'fixture.xlsx'
        fixture(path, columns, values, orphan)
        return export.build(path)

    def test_legacy_and_exact_delta(self):
        before = self.build()
        after = self.build((True,True), (PREFIX+'003970',PREFIX+'FRAN_RI_012-a-b'))
        self.assertEqual(before['schema_version'], '0.3.0')
        self.assertEqual(after['schema_version'], '0.4.0')
        self.assertEqual([x['identifiers']['garance'] for x in after['authorities']],
                         [PREFIX+'003970',PREFIX+'FRAN_RI_012-a-b'])
        stripped = copy.deepcopy(after)
        stripped['schema_version'] = '0.3.0'
        for a in stripped['authorities']:
            del a['identifiers']['garance']
        # La provenance doit décrire les octets du maître réellement exporté.
        self.assertNotEqual(before['provenance']['source_sha256'], after['provenance']['source_sha256'])
        stripped['provenance']['source_sha256'] = before['provenance']['source_sha256']
        self.assertEqual(before, stripped)

    def test_empty_columns(self):
        after = self.build((True,True))
        self.assertEqual(after['schema_version'], '0.4.0')
        self.assertTrue(all('garance' in a['identifiers'] and a['identifiers']['garance'] is None
                            for a in after['authorities']))

    def test_single_column(self):
        for columns in [(True,False),(False,True)]:
            with self.subTest(columns=columns), self.assertRaisesRegex(ValueError,'deux feuilles'):
                self.build(columns)

    def test_bad_uri(self):
        for uri in ['None', '123', PREFIX, PREFIX+'a/b', PREFIX+'a?b',
                    PREFIX+'a\n', ' '+PREFIX+'a', 'https://example.org/agent/1']:
            with self.subTest(uri=uri), self.assertRaisesRegex(ValueError,'URI Garance invalide'):
                self.build((True,True),(None,uri))

    def test_duplicate_across_kinds(self):
        with self.assertRaisesRegex(ValueError,'URI Garance dupliquée'):
            self.build((True,True),(PREFIX+'1',PREFIX+'1'))

    def test_orphan(self):
        with self.assertRaisesRegex(ValueError,'sans identifiant AdlFI'):
            self.build((True,True),orphan=True)


if __name__ == '__main__':
    unittest.main()
