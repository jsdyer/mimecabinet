"""Check that published answers are readable and editable without hidden state."""
from html.parser import HTMLParser
from pathlib import Path
import json
import subprocess
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=set(); self.links=[]; self.scripts=[]; self.canonicals=[]; self.h1s=0; self.text=[]; self.fields={}; self.current=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.add(a['id'])
        if tag=='h1':self.h1s+=1
        if tag=='a':self.links.append(a.get('href',''))
        if tag=='script' and a.get('src'):self.scripts.append(a['src'])
        if tag=='link' and a.get('rel')=='canonical':self.canonicals.append(a.get('href'))
        if tag=='input' and a.get('id'):self.fields[a['id']]=a.get('value','')
        if tag=='textarea':self.current=a.get('id');self.fields[self.current]=''
    def handle_data(self,text):
        self.text.append(text)
        if self.current:self.fields[self.current]+=text
    def handle_endtag(self,tag):
        if tag=='textarea':self.current=None

class WorkedExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['python3','scripts/build.py'],cwd=ROOT,check=True,capture_output=True)
        cls.tool=json.loads((ROOT/'tool.json').read_text())
        cls.examples=json.loads(subprocess.check_output(['node','scripts/example_data.mjs',str(ROOT)],cwd=ROOT,text=True))
    def test_each_published_answer_matches_its_editable_inputs(self):
        for example in self.examples:
            with self.subTest(example=example['slug']):
                path=ROOT/'dist'/example['slug']/'index.html';doc=Page();doc.feed(path.read_text())
                self.assertEqual(doc.h1s,1)
                self.assertEqual(doc.canonicals,['https://coolcode.ca'+self.tool['url']+example['slug']+'/'])
                self.assertIn(example['summary'],''.join(doc.text))
                self.assertIn(example['evidence'],''.join(doc.text))
                self.assertIn(example['anchor'],doc.ids)
                for key,value in example['fields'].items():self.assertEqual(doc.fields[key],str(value))
                for row in example['rows']:
                    for value in row:self.assertIn(str(value),''.join(doc.text))
                for src in doc.scripts:
                    if not urlsplit(src).scheme and not src.startswith('/'):
                        self.assertTrue((path.parent/src).is_file(),src)
                for href in doc.links:
                    if href.startswith('#'):self.assertIn(href[1:],doc.ids)
    def test_main_page_links_every_example_and_sitemap_uses_canonical_urls(self):
        text=(ROOT/'dist/index.html').read_text();sitemap=(ROOT/'dist/sitemap.xml').read_text()
        for example in self.examples:
            self.assertIn('./'+example['slug']+'/',text)
            self.assertIn('https://coolcode.ca'+self.tool['url']+example['slug']+'/',sitemap)
        self.assertNotIn('<lastmod>',sitemap)

if __name__=='__main__':unittest.main()
