"""Recette Chromium ciblée de la publication Organismes 1.52 (A02–A03)."""
from test_lieux_corse_pactols_navigateur import serveur
import json
from pathlib import Path

VERSION = json.loads((Path(__file__).resolve().parents[1] / 'docs/data/manifest.json').read_bytes())['modules']['organismes']['version_maitre']


def main():
    from playwright.sync_api import sync_playwright
    with serveur() as url, sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1360,'height':900})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))

        def consulter(ident):
            page.goto(url+'/organismes/?recette152='+ident+'#'+ident,
                      wait_until='domcontentloaded',timeout=45000)
            page.wait_for_function(
                "(id) => document.querySelector('#details')?.open && "
                "document.querySelector('#detail-content .detail-head .ident')?.textContent.trim()===id",
                arg=ident,timeout=45000)
            return page.locator('#details')

        def echelon():
            return page.locator('#detail-content dt').filter(
                has_text='Échelon institutionnel').locator(
                'xpath=following-sibling::dd[1]').inner_text().strip()

        consulter('SER-0027')
        assert page.locator('#dataset-version').inner_text()==VERSION
        assert echelon()=='Régional',echelon()

        for ident,expected in [
            ('SER-0047','Départemental'),
            ('SER-0151','National'),
            ('SER-0152','National'),
            ('SER-0191','National'),
            ('SER-0197','Non applicable'),
            ('SER-0107','Non applicable'),
        ]:
            modal=consulter(ident)
            assert echelon()==expected,(ident,echelon())
            if ident in ('SER-0151','SER-0152'):
                # Depuis 1.67B1, le parent documenté est la SDA ; le ministère
                # reste une appartenance ministérielle, non un parent immédiat.
                assert modal.locator('button.attachment-link[data-detail="SER-0037"]').count()>=1,ident
            if ident=='SER-0191':
                assert modal.locator('button.attachment-link[data-detail="ORG-0137"]').count()>=1

        for ident,unverified in [('SER-0178','ORG-0700'),('SER-0202','ORG-0755')]:
            modal=consulter(ident)
            assert echelon()=='Non renseigné',(ident,echelon())
            assert modal.locator(f'button.attachment-link[data-detail="{unverified}"]').count()==0

        # Garance 1.68 : liens, absence de ligne vide, recherche et CSV.
        if VERSION in ('1.68','1.69'):
            import csv
            prefix='https://rdf.archives-nationales.culture.gouv.fr/agent/'
            for ident,code in [('ORG-0315','003970'),('SER-0205','005170'),
                               ('SER-0207','005406'),('SER-0208','005662')]:
                modal=consulter(ident)
                link=modal.locator('a[href="'+prefix+code+'"]')
                assert link.count()==1,ident
                assert link.inner_text()==code,ident
            modal=consulter('ORG-0004')
            assert modal.locator('dt').filter(has_text='Archives nationales — Garance').count()==0
            page.locator('#close-details').click()
            page.locator('#query').fill(prefix+'005170')
            page.wait_for_function("document.querySelector('#result-count strong')?.textContent.trim()==='1'")
            assert page.locator('#cards [data-detail="SER-0205"]').count()==1
            with page.expect_download() as downloaded:
                page.locator('#csv-export').click()
            with open(downloaded.value.path(),encoding='utf-8-sig',newline='') as stream:
                rows=list(csv.DictReader(stream,delimiter=';'))
            assert len(rows)==1 and rows[0]['Identifiant']=='SER-0205'
            assert rows[0]['Garance']==prefix+'005170'
            print('GARANCE_168_NAVIGATEUR_OK')

        assert not errors,errors
        print('ORGANISMES_152_NAVIGATEUR_OK : historiques, non applicables, rattachements provisoires')
        browser.close()


if __name__=='__main__':
    main()
