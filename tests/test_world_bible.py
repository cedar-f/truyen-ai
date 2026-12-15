import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

from truyen_ai import world_bible as wb, world_source, character_design
from truyen_ai.store import StoryError, Store, digest
from truyen_ai.workflow import ChapterRun
from test_workflow import LocalAgentFixture


class MemoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name))
        for story in ("mot","hai"):
            self.store.add_story(story, "Truyện "+story)
            for n in range(1,5):
                self.store.add_chapter(story,n,"Trở về","Mây đợi ở bến sông.")
        self.one,self.two,self.three,self.four = [self.run_at(i) for i in range(1,5)]

    def run_at(self,n):
        return ChapterRun(self.store,"mot",n,runner=LocalAgentFixture())

    def test_chapter_reveal_expiry_history_and_isolation(self):
        values = dict(subject="Mây",detail="Mây là chị An",kind="secret",known_by=["An"],start=1,reveal=2,until=3)
        wb.author_fact(self.one,values)
        self.assertFalse(wb.retrieve(self.one,"Mây",current=True))
        self.assertEqual(wb.retrieve(self.two,"Mây")[0]["known_by"],["An"])
        self.assertFalse(wb.retrieve(self.four))
        self.assertEqual(wb.retrieve(self.four,at=1)[0]["status"],"locked")
        self.assertFalse(wb.retrieve(ChapterRun(self.store,"hai",3)))
        self.assertIn("Mây là chị An",str(self.two.segment_payload(["Mây"],0)))
        with self.assertRaises(StoryError):
            wb.author_fact(self.one,dict(values,start=4))
        self.assertEqual(wb.dashboard(self.two,q="chị An")["count"],1)
        self.assertEqual(wb.dashboard(self.two,q="Mây An")["count"],0)

    def test_unapproved_source_and_replacement(self):
        agent = Mock()
        def result(role,unit,schema,prompt,label,check):
            tag = "s001" if '"s001"' in prompt else "p00001"
            response = dict(facts=[dict(subject="Mây",detail="Đợi thuyền",kind="event",source=tag,
                                           known_by=[],period="nay",status="explicit")])
            check(response)
            return response
        agent.request.side_effect = result
        self.assertTrue(wb.build(self.one,agent))
        self.assertFalse(wb.build(self.one,agent))
        self.assertFalse(wb.retrieve(self.two))
        self.assertFalse(wb.retrieve(self.two,current=True))
        self.one.draft()
        self.one.approve()
        self.assertFalse(wb.retrieve(self.one,current=True))
        wb.build(self.one,agent)
        self.assertFalse(wb.retrieve(self.one,current=True,position=0))
        self.assertEqual(len(wb.retrieve(self.one,current=True,position=1)),1)
        self.assertEqual(wb.retrieve(self.two,"Mây")[0]["layer"],"approved")
        self.assertEqual(agent.request.call_count,2)
        self.one.update_source("Đổi",digest(self.one.source()))
        self.assertFalse(wb.retrieve(self.two))

    def test_bad_evidence_never_committed(self):
        agent = Mock()
        def bad(*args,check):
            check({"facts":[]})
        agent.request.side_effect = bad
        with self.assertRaises(StoryError):
            wb.build(self.one,agent)
        self.assertFalse(wb.retrieve(self.one,current=True))

    def test_script_repairs_require_confirmed_evidence(self):
        from truyen_ai import script_quality
        issue = dict(scene=1,field="timeline",rule_id="TIMELINE_LAYER_ERROR",evidence_source="WORLD_BIBLE",
                     evidence_quote="Mây chưa gặp An",message="Sai thời điểm",fix_hint="Sửa thời điểm")
        fact = dict(detail=issue["evidence_quote"],layer="approved",status="explicit")
        context = dict(source="",reading_notes={},address_matrix_vi={},continuity=[],segment_id="d001",
                       scenes=[dict(timeline="nay")],world_bible=dict(facts=[fact]))
        self.assertTrue(script_quality.findings([issue],context)[0]["evidence_verified"])
        fact["status"]="reported"
        self.assertFalse(script_quality.findings([issue],context)[0]["evidence_verified"])

    def test_epub_spine_skips_future_and_duplicate_numbers(self):
        path = self.one.path/"book.epub"
        with ZipFile(path,"w") as f:
            f.writestr("META-INF/container.xml",'<container><rootfile full-path="book.opf"/></container>')
            f.writestr("book.opf",'<package><manifest>'+''.join(
                f'<item href="{i}.html" id="c{i}"/>' for i in range(3))+
                '</manifest><spine>'+''.join(f'<itemref idref="c{i}"/>' for i in (1,0,2))+'</spine></package>')
            for i in range(3):
                f.writestr(str(i)+".html",f'<h2>Chương {1 if i==1 else 2}</h2><p>Mây {i}</p>')
        stats=world_source.index(self.one,path)
        self.assertEqual(stats["chapters"],3)
        self.assertFalse(world_source.search(self.one,"Mây")["matches"])
        self.assertEqual([r["text"] for r in world_source.search(self.four,"Mây")["matches"]],["Mây 1"])

    def test_item_history_filters_form_and_later_transfers(self):
        world=dict(scenes=[dict(id=s) for s in ("s1","s2","s3")])
        item=dict(item="Nhẫn",form="a",owner="Mây",scene="s1",status="present")
        design=dict(forms=[],changes=[item,dict(item,scene="s2",form="b"),dict(item,scene="s3",status="lost")])
        self.assertEqual(character_design.at(design,world,"s2",["a"])["changes"],[item])
        self.assertEqual(character_design.at(design,world,"s3",["a"])["changes"][0]["status"],"lost")

    def test_costume_gaps_preserve_known_details_without_inventing_losses(self):
        form=dict(id="a",identity="Mây",period="Nay",wardrobe="Áo xanh")
        world=dict(forms=[form,dict(form,id="b",period="Xưa",wardrobe="Áo trắng")],baseline_forms={"b":{}})
        shots=[dict(scene_id=tag,cast=[dict(form=k,props=note)]) for tag,k,note in
               (("s1","a","Khăn"),("s2","a","Khăn"),("s3","b","Không"))]
        catalog=character_design.inventory(dict(direction=dict(world=world),scenes=shots),{},[])
        self.assertEqual(catalog["a"]["storyboard"],[dict(text="Khăn",frames=["s1","s2"])])
        self.assertEqual(catalog["b"]["costume"],"Áo trắng")
        self.assertEqual(catalog["b"]["status"],[])
        self.assertEqual(catalog["b"]["storyboard"],[])

    def test_isolated_art_lookup_only_accepts_cited_phrases_for_matching_person(self):
        path=self.one.path/"art.epub"
        with ZipFile(path,"w") as f:
            f.writestr("META-INF/container.xml",'<container><rootfile full-path="book.opf"/></container>')
            f.writestr("book.opf",'<package><manifest><item href="a.html" id="a"/></manifest>'
                       '<spine><itemref idref="a"/></spine></package>')
            f.writestr("a.html",'<h2>Chương 8</h2><p>Tiểu Vân khoác áo xanh, trở thành nữ vương.</p>')
        world_source.index(self.one,path)
        self.one.draft()
        self.one.approve()
        world=dict(forms=[dict(id=k,identity=n,period="nay") for k,n in (("a","Mây"),("b","An"))])
        agent=Mock()
        agent.request.return_value=dict(motifs=[dict(form=k,source=s,phrase=t) for k,s,t in
            (("a","1.1","áo xanh"),("b","1.1","áo xanh"),("a","1.3","áo xanh"),("a","1.1","khăn đỏ"))])
        def lookup():
            return character_design.art_notes(self.one,agent,world,{"a":dict(name="Mây",aliases=["Tiểu Vân"])})
        self.assertEqual(lookup(),[])
        wb.configure(self.one,dict(mode="sequel",inheritance="high",policy="hybrid"))
        notes=lookup()
        self.assertEqual([m["phrase"] for m in notes],["áo xanh"])
        self.assertEqual(lookup(),notes)
        self.assertEqual(agent.request.call_count,1)
        self.assertNotIn("nữ vương",str(notes))
        self.assertNotIn("áo xanh",str(wb.context(self.two,"Tiểu Vân",current=True)))
        wb.configure(self.one,dict(mode="sequel",inheritance="high",policy="incremental"))
        self.assertFalse(lookup())
