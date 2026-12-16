"""Contrôles des instantanés publiés 1.47 et 1.49 : provenance, Inrap et historique."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs/data/organismes.json'
SOURCES = {
    'AdlFI_referentiel_HIST07_9_CANDIDAT.xlsx': '2d402f3fd2db4ecdb171db1a8138202754b404eb490abb737d37b071c440f4e0',
    'AdlFI_referentiel_1-68_Garance_CANDIDAT_NON_VALIDE.xlsx':
        '1bf556bfda54344dadcb6e132c60bd2839e82ad89d015d630e02f7fd5e90535c',
    'AdlFI_referentiel_1-47_20261111_echelons_competences_Inrap.xlsx':
        '1138c330f59c91c301d0cb6a5136c1e1347fbf491a75a9bddfe7d9b9fa83df51',
    'AdlFI_referentiel_1-49_20261111_Historique_consolide.xlsx':
        '41c39072771435c4b5d18eccfee7483aa82af5f3f43c8f06d4d4c8cd13261642',
    'AdlFI_referentiel_1-49_enrichi_relations_586_20261120.xlsx':
        '2fcec08dccecc1532cbd25b590514118156e0161292de4b368d665ca992768f4',
    'AdlFI_referentiel_1-50_lot_institutionnel_20261120_QUALIFIE_RECETTE.xlsx':
        '6b6bf9a0ea0da8c54a56fc4b33224ac1161b5f885b599a0a4c6ca2d71cfe0668',
    'AdlFI_referentiel_1-51_affiliations_federales_20261120_RECETTE.xlsx':
        'af3ee809099a28373a5b183afe70af27066aeb3d23e1776fd501a192be91e1d4',
    'AdlFI_referentiel_1-52_A02_A03_QUALIFIE_CANDIDAT.xlsx':
        '373091d86be0378313068e64db842be45a99a3a71bdf21f57b0915c77a7772d5',
    'AdlFI_referentiel_1-53_A05_AFAN_CNRS_INRAP_CANDIDAT.xlsx':
        'fbea8c20b5867e742fa6bf82e058409c249c1017e0d0ec61e9612f926b878415',
    'AdlFI_referentiel_1-54_A05B_CNRS_INRAP_LABOS_CANDIDAT.xlsx':
        '32e69ba481331a0f1470c93ae40827e69dbb58cca20d739921459be30b218f15',
    'AdlFI_referentiel_1-55_A05C_GAVS_PRETECH_INRAP_CANDIDAT.xlsx':
        '2bd1df994401624fe84c0d696d1ecb1d13266d9b03cadb7ef76e3b65d3ae3c35',
    'AdlFI_referentiel_1-56_A05D_GAVS_PRETECH_QUALIFIE_CANDIDAT.xlsx':
        '0410751ceaea8831cac45935afc65dd71b2b187060f0641215c90ad1822ac389',
    'AdlFI_referentiel_1-57_A05E_NANTES_GAVS_QUALIFIE_CANDIDAT.xlsx':
        '8408870084fc5bd2407f75a36cb308e28c220e21d1b3f03a61254bf03a87a009',
    'AdlFI_referentiel_1-58_A05F_ARCHEO_ATLANTICA_CANDIDAT.xlsx':
        '6aa15da3019bc0a08987cd48631e95d09172d36b9fb80009b10a9636f1bf67d8',
    'AdlFI_referentiel_1-59_activites_CANDIDAT.xlsx':
        '3926b703b9e0fb20d3ed09068282ca97ea718eff14659ba8e3692b2cae0fe53e',
    'AdlFI_referentiel_1-60_lot01_quatre_activites_CANDIDAT.xlsx':
        '70aeff4fedc66a54d1a45240af0d22cee1130565e2b29cefb1495e83aa434098',
    'AdlFI_referentiel_1-61_lot01_activites_et_date_CANDIDAT.xlsx':
        'fb475d0270ca74757c7d34dc97978897dccdf5b12cc10c2ec8aa3f35a65e8b98',
    'AdlFI_referentiel_1-62_lot01_huit_associations_CANDIDAT.xlsx':
        '430cef30bd9aa2cd0a70e2b6c384f9cbc91cc7aca4e8d70b53de7a666645cc52',
    'AdlFI_referentiel_1-67B1_services_specialises_VALIDE_RECETTE.xlsx':
        'cc8165f9cfafa0d4e9c6a53179cd471e0cf5c1dd05874648f892f2fea19df7b2',
    'AdlFI_referentiel_1-67_hierarchie_historique_lotA_VALIDE_RECETTE.xlsx':
        '64a2feea2d8f25b46e0139ab34e5d11070313385c2f8eceb485da1e5063c7177',
    'AdlFI_referentiel_1-66_hierarchie_centrale_VALIDE_RECETTE.xlsx':
        '5b81eac41b625e58ad4b4f9cb168ff97bd85ed537bbf1c0b18e82a9c00514c0a',
    'AdlFI_referentiel_1-65_territoires_lot01_CANDIDAT_NON_VALIDE.xlsx':
        '51fd60b9f0daaf4f93568007ac8c6a8da20b74e1b0e27820683c2238e02989bd',
    'AdlFI_referentiel_1-63_lot02_quatorze_activites_CANDIDAT.xlsx':
        '2e268a62f160df289ce3b85e078ea01deb888e005408beaebc37811cc9c50ad6',
}

class PublicationSnapshotsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DATA.read_text(encoding='utf-8'))
        cls.by_id = {x['id']: x for x in cls.data['authorities']}
        cls.relations = {x['id']: x for x in cls.data['relations']}

    def test_provenance_and_counts(self):
        d = self.data
        source = d['provenance']['source_filename']
        self.assertIn(source, SOURCES)
        self.assertEqual(d['provenance']['source_sha256'], SOURCES[source])
        self.assertEqual(len(self.by_id), 961)
        self.assertEqual(len(self.relations), 619)
        self.assertEqual(d['totals']['organismes'], 754)
        self.assertEqual(d['totals']['services'], 207)
        self.assertEqual(d['totals']['catalog_included'], 708)

    def test_historical_publication_and_adera_correction(self):
        # Les historiques enrichis s'appliquent à toutes les versions >= 1.49.
        source = self.data['provenance']['source_filename']
        match = re.match(r'^AdlFI_referentiel_1-(\d+)(?:[A-Z]\d*)?_', source)
        version = 69 if source == 'AdlFI_referentiel_HIST07_9_CANDIDAT.xlsx' else int(match.group(1)) if match else None
        self.assertIsNotNone(version, 'Version du maître non reconnue')
        is_149 = version >= 49
        histories = [
            (a['id'], h)
            for a in self.data['authorities'] if a['kind'] == 'ORG'
            for h in a['names']['history']
        ]
        service_histories = [
            h for a in self.data['authorities'] if a['kind'] == 'SER'
            for h in a['names']['history']
        ]
        # Le lot B1 ajoute exactement la variante éditoriale du CNRAS.
        is_167b1 = source in ('AdlFI_referentiel_1-67B1_services_specialises_VALIDE_RECETTE.xlsx',
                              'AdlFI_referentiel_1-68_Garance_CANDIDAT_NON_VALIDE.xlsx',
                              'AdlFI_referentiel_HIST07_9_CANDIDAT.xlsx')
        self.assertEqual(len(service_histories), 99 if is_167b1 else 98)
        if is_167b1:
            self.assertEqual(
                [(a['id'], h['id']) for a in self.data['authorities']
                 if a['kind'] == 'SER' for h in a['names']['history']
                 if h['id'] == 'HIS-SER-0099'],
                [('SER-0152', 'HIS-SER-0099')])
            history = self.by_id['SER-0152']['names']['history'][0]
            self.assertEqual(history['type'], 'variante')
            self.assertEqual((history['start'], history['end']), (None, None))
        if is_149:
            self.assertEqual(len(histories), 144)
            self.assertEqual([(a,h['id']) for a,h in histories if h['id']=='HIS-0144'], [('ORG-0763','HIS-0144')])
            # Les 140 entrées de l'instantané 1.49 restent présentes ;
            # les trois nouveaux historiques, dont GECAG, sont conservés.
            self.assertIn('HIS-0143', {h['id'] for _, h in histories})
            added = [(authority, h) for authority, h in histories
                     if h.get('id') in {
                         f'HIS-{n:04d}' for n in range(67, 125)}]
            self.assertEqual(len(added), 58)
            self.assertEqual(
                {h['id'] for _, h in added},
                {f'HIS-{n:04d}' for n in range(67, 125)})
            self.assertEqual(len({authority for authority, _ in added}), 57)
            self.assertEqual(
                sum(h['type'] == 'designation_historique_organe'
                    for _, h in added), 48)
            self.assertEqual(
                {authority for authority, h in added if h['validation'] == 'a_verifier'},
                {'ORG-0409', 'ORG-0590', 'ORG-0670'})
            self.assertTrue(all(h.get('source') for _, h in added))
            self.assertEqual(self.by_id['ORG-0662']['names']['acronym'], 'ADERA')
        else:
            self.assertEqual(len(histories), 66)
            self.assertIsNone(self.by_id['ORG-0662']['names']['acronym'])

    def test_eight_inrap_directions(self):
        levels = {'SER-0168': 'regional', 'SER-0169': 'regional',
                  'SER-0170': 'interregional', 'SER-0171': 'regional',
                  'SER-0172': 'interregional', 'SER-0173': 'regional',
                  'SER-0174': 'interregional', 'SER-0175': 'interregional'}
        for i, (sid, competence) in enumerate(levels.items(), 221):
            rec = self.by_id[sid]
            self.assertTrue(rec['names']['preferred'].startswith('Inrap '))
            self.assertEqual(rec['kind'], 'SER')
            self.assertEqual(rec['classification']['level'], 'national')
            self.assertEqual(rec['classification']['level_origin']['org_ids'], ['ORG-0008'])
            self.assertEqual(rec['classification']['territorial_competence'], competence)
            self.assertEqual(rec['usage']['affiliations_linked'], 0)
            self.assertEqual(rec['usage']['source_occurrences_linked'], 0)
            rel = self.relations[f'RSE-{i:04d}']
            self.assertEqual((rel['source'], rel['target'], rel['type']),
                             (sid, 'ORG-0008', 'rattachement_service'))

    def test_thau_historical_succession(self):
        old = self.by_id['ORG-0676']
        self.assertFalse(old['activity']['active'])
        self.assertFalse(old['presentation']['visible'])
        self.assertEqual(old['usage']['affiliations_linked'], 0)
        self.assertEqual(self.relations['REL-0306']['target'], 'ORG-0214')
        self.assertEqual(self.by_id['ORG-0214']['activity']['start'], '2017-01-01')
        self.assertEqual(self.by_id['ORG-0659']['classification']['level'], None)

    def test_source_affiliations_not_propagated(self):
        self.assertEqual(
            self.by_id['ORG-0008']['usage']['affiliations_linked'], 46)
        self.assertEqual(
            self.by_id['ORG-0008']['usage']['source_occurrences_linked'], 270)

if __name__ == '__main__':
    unittest.main()
