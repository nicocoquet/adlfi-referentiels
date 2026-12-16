#!/usr/bin/env python3
"""Vérifications du JSON de publication, sans dépendances externes."""
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from scripts import export_organismes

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


class TestReferentielOrganismes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(DATA.read_text(encoding='utf-8'))
        cls.authorities = {x['id']: x for x in cls.d['authorities']}

    def test_identifiers_and_counts(self):
        self.assertEqual(len(self.authorities), len(self.d['authorities']))
        self.assertEqual(self.d['totals']['authorities'], len(self.authorities))
        self.assertEqual(self.d['totals']['catalog_included'],
                         sum(x['presentation']['visible'] for x in self.authorities.values()))
        self.assertEqual(self.d['totals']['catalog_excluded'],
                         sum(not x['presentation']['visible'] for x in self.authorities.values()))

    def test_published_sector_resolution(self):
        # Les secteurs des SER restent tous résolus après migration 1.50.
        name = self.d['provenance']['source_filename']
        self.assertIn(name, SOURCES)
        self.assertEqual(self.d['provenance']['source_sha256'], SOURCES[name])
        services = [a for a in self.authorities.values() if a['kind'] == 'SER']
        self.assertEqual(len(services), 207)
        inherited = [a for a in services if a['classification']['sector_origin']['method'] == 'inherited']
        explicit = [a for a in services if a['classification']['sector_origin']['method'] == 'explicit']
        self.assertEqual(len(inherited), 2)
        self.assertEqual(len(explicit), 205)
        self.assertEqual(
            {a['id'] for a in inherited}, {'SER-0116', 'SER-0149'})
        for a in inherited:
            self.assertIn(a['classification']['sector'], ('public', 'prive'))
            self.assertTrue(a['classification']['sector_origin']['org_ids'])
            self.assertFalse(a['quality']['sector_unresolved'])
        for a in explicit:
            self.assertIn(a['classification']['sector'], ('public', 'prive'))
            self.assertEqual(a['classification']['sector_origin']['field'], 'Services.secteur_institutionnel')
            self.assertFalse(a['quality']['sector_unresolved'])
        self.assertEqual(self.d['totals']['service_sector_unresolved_ids'], [])
        self.assertEqual(self.d['totals']['service_sector_resolution'], {'prive': 3, 'public': 204})
        visible = [a for a in self.authorities.values() if a['presentation']['visible']]
        self.assertEqual(sum(a['classification']['sector'] == 'public' for a in visible), 476)
        self.assertEqual(sum(a['classification']['sector'] == 'prive' for a in visible), 231)
        self.assertEqual({a['id'] for a in visible if a['classification']['sector'] is None}, {'ORG-0774'})
        scp = self.authorities['ORG-0292']
        self.assertEqual(scp['classification']['bsr'], 'PRIV')
        self.assertEqual(scp['classification']['sector'], 'public')

    def test_archeologie_alsace_legal_succession_1_41(self):
        old = self.authorities['ORG-0093']
        new = self.authorities['ORG-0675']
        self.assertEqual(old['names']['preferred'], 'Archéologie Alsace')
        self.assertEqual(new['names']['preferred'], 'Archéologie Alsace')
        self.assertEqual(old['classification']['type'], 'etablissement_public')
        self.assertEqual(new['classification']['type'], 'syndicat_mixte')
        self.assertEqual(old['classification']['sector'], 'public')
        self.assertEqual(new['classification']['sector'], 'public')
        self.assertIsNone(old['classification']['level'])
        self.assertIsNone(new['classification']['level'])
        self.assertFalse(old['activity']['active'])
        self.assertEqual(old['activity']['end'], '2020-12-11')
        self.assertTrue(new['activity']['active'])
        self.assertEqual(new['activity']['start'], '2020-12-11')
        self.assertEqual(old['usage']['source_occurrences_linked'], 181)
        self.assertEqual(old['usage']['affiliations_linked'], 2)
        self.assertEqual(old['usage']['affiliations_validated'], 2)
        self.assertEqual(new['usage']['source_occurrences_linked'], 0)
        self.assertEqual(new['usage']['affiliations_linked'], 0)
        self.assertEqual(old['names']['history'][0]['end'], '2016-10-14')
        self.assertEqual(old['names']['legal_status_history'][0]['legal_form'],
                         'institution_interdepartementale')
        self.assertEqual(new['names']['legal_status_history'][0]['legal_form'],
                         'syndicat_mixte_ouvert')
        # Le logo historique ORG-0093 a été ajouté au lot de publication
        # 1.49 ; son absence était propre à l'instantané 1.47.
        match = re.match(r'^AdlFI_referentiel_1-(\d+)(?:[A-Z]\d*)?_', self.d['provenance']['source_filename'])
        version = 69 if self.d['provenance']['source_filename'] == 'AdlFI_referentiel_HIST07_9_CANDIDAT.xlsx' else int(match.group(1)) if match else None
        self.assertIsNotNone(version, 'Version du maître non reconnue')
        is_149 = version >= 49
        self.assertEqual(
            old['presentation']['media']['logo'],
            'assets/organismes/ORG-0093.jpg' if is_149 else None)
        self.assertEqual(
            new['presentation']['media']['logo'],
            'assets/organismes/ORG-0675.jpg' if is_149
            else 'assets/organismes/ORG-0675-logo.webp')
        if is_149:
            self.assertTrue((ROOT / 'docs/assets/organismes/ORG-0093.jpg').is_file())
            self.assertTrue((ROOT / 'docs/assets/organismes/ORG-0675.jpg').is_file())
        self.assertEqual(old['website'], 'https://www.archeologie.alsace/')
        self.assertEqual(new['website'], 'https://www.archeologie.alsace/')
        rels = {r['id']: r for r in self.d['relations']}
        self.assertEqual(
            (rels['REL-0305']['source'], rels['REL-0305']['target'],
             rels['REL-0305']['type'], rels['REL-0305']['start'],
             rels['REL-0305']['validation']),
            ('ORG-0093', 'ORG-0675', 'succession_institutionnelle',
             '2020-12-11', 'valide'))
        self.assertEqual(rels['REL-0054']['validation'], 'a_verifier')
        # Une relation non validée ne constitue pas une tutelle établie.

    def test_published_institutional_levels_lot01(self):
        self.assertEqual(self.authorities['ORG-0249']['classification']['type'],
                         'epci')
        self.assertEqual(self.authorities['ORG-0249']['classification']['level'],
                         'intercommunal')
        self.assertEqual(self.authorities['ORG-0249']['names']['legal_status_history'][0]['legal_form'],
                         'communaute_agglomeration')
        self.assertEqual(self.authorities['ORG-0429']['classification']['level'],
                         'communal')
        lyon = self.authorities['ORG-0650']
        self.assertEqual(lyon['classification']['type'], 'collectivite_territoriale')
        self.assertEqual(lyon['classification']['level'], 'metropolitain')
        self.assertEqual(lyon['names']['legal_status_history'][0]['legal_form'],
                         'collectivite_statut_particulier')

    def test_identity_hierarchy(self):
        musee=self.authorities['ORG-0013']
        ville=self.authorities['ORG-0027']
        self.assertTrue(musee['presentation']['visible'])
        self.assertFalse(ville['presentation']['visible'])
        self.assertTrue(any(r['source']=='ORG-0013' and r['target']=='ORG-0027'
                            and r['validation']=='valide' for r in self.d['relations']))

    def test_relations_refer_to_existing_authorities(self):
        for r in self.d['relations']:
            self.assertIn(r['source'], self.authorities)
            self.assertIn(r['target'], self.authorities)
        self.assertTrue(any(r['id']=='REL-0287' and r['target']=='ORG-0632'
                            for r in self.d['relations']))

    def test_laboratory_designation_is_not_duplicated(self):
        self.assertEqual(self.authorities['ORG-0001']['identifiers']['lab'], 'UMR 7299')
        for record in self.authorities.values():
            self.assertNotIn('umr',record['identifiers'])

    def test_atemporelle_continuity_and_provisional_history(self):
        r=self.authorities['ORG-0237']
        h=r['names']['legal_status_history']
        self.assertEqual(len(h),2)
        self.assertEqual([(x['start'],x['type']) for x in h],
                         [('1998','association'),('2011','entreprise')])
        self.assertTrue(all(x['validation']=='a_verifier' for x in h))

    def test_no_editorial_comments(self):
        text=DATA.read_text(encoding='utf-8')
        self.assertNotIn('"commentaire"',text)
        self.assertNotIn('"source_documentaire"',text)
        self.assertNotIn('"editorial"',text)

    def test_shared_authority_media_and_unique_roles(self):
        # Les anciens noms, les autres formats et le rôle illustration ne sont
        # jamais explorés ; le logo se déduit de l'ID stable.
        self.assertEqual(export_organismes.SITE_ROOT, ROOT / 'docs')
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / 'assets/organismes'
            folder.mkdir(parents=True)
            (folder / 'ORG-0004-logo.svg').write_text('<svg/>', encoding='utf-8')
            (folder / 'ORG-0001-illustration.webp').write_bytes(b'image')
            with patch.object(export_organismes, 'SITE_ROOT', root):
                self.assertEqual(export_organismes.media_for('ORG-0004'),
                                 {'image': None, 'logo': None})
                self.assertEqual(export_organismes.media_for('ORG-0001'),
                                 {'image': None, 'logo': None})
                self.assertEqual(export_organismes.media_for('ORG-NONVALIDE'),
                                 {'image': None, 'logo': None})
                (folder / 'ORG-0001.jpg').write_bytes(b'jpeg')
                self.assertEqual(export_organismes.media_for('ORG-0001'),
                                 {'image': None,
                                  'logo': 'assets/organismes/ORG-0001.jpg'})
                (folder / 'ORG-0001.jpg').unlink()
                self.assertEqual(export_organismes.media_for('ORG-0001'),
                                 {'image': None, 'logo': None})

    def test_all_published_logos_are_present_and_unique(self):
        import re
        folder = ROOT / 'docs/assets/organismes'
        files = [
            p for p in folder.iterdir()
            if p.is_file()
            and not p.name.startswith('.')
            and p.name != 'README.md'
        ]
        for fichier in files:
            self.assertRegex(fichier.name, r'^(?:ORG|SER)-[0-9]{4}\.jpg$')
        canonical = {'assets/organismes/' + p.name for p in files}
        self.assertGreaterEqual(len(canonical), 397)
        ids = set(self.authorities)
        # Un ancien JPEG peut subsister pour préserver une URL directe, mais
        # seulement si son identifiant est un alias explicite et les deux
        # JPEG sont strictement identiques (aucun autre orphelin accepté).
        from hashlib import sha256
        aliases = {a['from']: a['to'] for a in self.d.get('aliases', [])}
        for ref in canonical:
            ident = Path(ref).stem
            if ident in ids:
                continue
            self.assertIn(ident, aliases, f'Logo orphelin : {ref}')
            target = folder / (aliases[ident] + '.jpg')
            self.assertTrue(target.is_file(), f'Logo canonique manquant pour {ident}')
            self.assertEqual(sha256((folder / (ident + '.jpg')).read_bytes()).digest(),
                             sha256(target.read_bytes()).digest(),
                             f'Logo ancien divergent de son canonique : {ident}')
        for ident, record in self.authorities.items():
            media = record['presentation']['media']
            self.assertIsNone(media['image'])
            ref = media['logo']
            if ref is None:
                continue
            self.assertEqual(ref, f'assets/organismes/{ident}.jpg')
            self.assertIn(ref, canonical, f'Logo référencé mais absent : {ref}')
        # Contrats historiques des identifiants, sans anciens fichiers WebP.
        self.assertEqual(self.authorities['ORG-0079']['presentation']['media']['logo'],
                         'assets/organismes/ORG-0079.jpg')
        self.assertEqual(self.authorities['SER-0083']['presentation']['media']['logo'],
                         'assets/organismes/SER-0083.jpg')
        self.assertEqual(self.authorities['SER-0155']['presentation']['media']['logo'],
                         'assets/organismes/SER-0155.jpg')
        self.assertEqual(self.authorities['ORG-0242']['presentation']['media']['logo'],
                         'assets/organismes/ORG-0242.jpg')

    def test_laboratory_cards_keep_the_standard_grid(self):
        # Les laboratoires ne doivent pas occuper les deux colonnes :
        # le résultat filtré doit conserver la même largeur de cartouche.
        import re
        css = (ROOT / 'docs/assets/site.css').read_text(encoding='utf-8')
        grid = re.search(r'\.cards\s*\{([^}]*)\}', css)
        self.assertIsNotNone(grid)
        self.assertIn('grid-template-columns:repeat(2,minmax(0,1fr))',
                      grid.group(1))
        lab = re.search(r'\.cards\s+\.laboratory-card\s*\{([^}]*)\}', css)
        self.assertIsNotNone(lab)
        self.assertNotIn('grid-column', lab.group(1))
        self.assertIn('.cards.list-mode{grid-template-columns:1fr}', css)
        band = re.search(r'\.lab-logo-band\s*\{([^}]*)\}', css)
        self.assertIsNotNone(band)
        self.assertIn('justify-content:center', band.group(1))

    def test_culture_master_consolidation(self):
        # Jalons historiques conservés après migration du maître 1.41.
        expected = {
            'ORG-0023': '1959-02-03',
            'ORG-0035': '1969', 'ORG-0055': '1980',
            'ORG-0057': '1969', 'ORG-0067': '1969',
            'ORG-0041': '1981-12-20', 'ORG-0042': '1992',
            'ORG-0043': '1984-07', 'ORG-0044': '1989',
            'ORG-0051': '2016', 'ORG-0478': '1990',
            'ORG-0314': '1882', 'ORG-0083': '2013-03-01',
            'SER-0083': '1996-01-11', 'SER-0111': '1999-01-01',
            'SER-0118': '1975',
            'SER-0151': '1966-09-30', 'SER-0152': '1980',
        }
        for key, start in expected.items():
            self.assertEqual(self.authorities[key]['activity']['start'], start,
                             key)
        self.assertFalse(self.authorities['ORG-0042']['activity']['active'])
        self.assertEqual(self.authorities['ORG-0042']['activity']['end'],
                         '2019-12-31')
        self.assertEqual(self.authorities['ORG-0478']['names']['history'][0]['label'],
                         'École nationale du patrimoine')
        self.assertEqual(len(self.authorities['ORG-0041']['names']['history']), 2)
        self.assertEqual(self.authorities['SER-0151']['names']['history'][0]['start'],
                         '1991')
        self.assertEqual(self.authorities['SER-0083']['names']['history'], [])
        self.assertEqual(self.d['totals']['organismes'], 754)
        self.assertEqual(self.d['totals']['services'], 207)
        self.assertEqual(len(self.d['relations']), 619)
        rels = {rel['id']: rel for rel in self.d['relations']}
        for key, src, dst, role in [
            ('REL-0288','ORG-0478','ORG-0023','tutelle'),
            ('RSE-0130','SER-0151','SER-0083','fusion_constitutive'),
            ('RSE-0131','SER-0152','SER-0083','fusion_constitutive'),
            ('RSE-0132','SER-0111','ORG-0023','rattachement_service'),
            ('RSE-0133','SER-0118','SER-0037','rattachement_service')]:
            self.assertEqual((rels[key]['source'], rels[key]['target'],
                              rels[key]['type'], rels[key]['validation']),
                             (src, dst, role, 'valide'))


    def test_2026_preventive_archaeology_operators(self):
        # Les nouvelles autorités des listes ministérielles sont distinctes de leurs tutelles.
        expected = {
            'SER-0157': 'ORG-0653',
            'SER-0158': 'ORG-0654',
            'SER-0159': 'ORG-0240',
            'SER-0160': 'ORG-0145',
            'SER-0161': 'ORG-0096',
            'SER-0162': 'ORG-0102',
            'SER-0163': 'ORG-0655',
            'SER-0164': 'ORG-0339',
            'SER-0165': 'ORG-0294',
            'SER-0166': 'ORG-0189',
        }
        relations = {(r['source'], r['target'], r['type'], r['validation'])
                     for r in self.d['relations']}
        self.assertEqual(self.d['totals']['authorities'], 961)
        for service, tutelle in expected.items():
            self.assertIn(service, self.authorities)
            self.assertIn(tutelle, self.authorities)
            self.assertIn((service, tutelle, 'rattachement_service', 'valide'), relations)

    def test_site_files_exist(self):
        self.assertTrue((ROOT/'docs/index.html').exists())
        for p in ['lieux','personnes','autorites','organismes','natures-operations']:
            self.assertTrue((ROOT/f'docs/{p}/index.html').exists())
        self.assertTrue((ROOT/'docs/.nojekyll').exists())


if __name__=='__main__': unittest.main()
