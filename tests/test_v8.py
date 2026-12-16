import unittest
from types import SimpleNamespace
from unittest.mock import patch
from truyen_ai import continuity as c
from truyen_ai.store import StoryError
from truyen_ai.image_batches import image_dependencies


def chapter():
    return dict(jobs=[dict(kind="shot", id=t, group=t, approved=True, file=t+".png") for t in "abc"],
                scene_groups={t:dict(id=t,shots=[t],background="base") for t in "abc"},
                scenes=[dict(scene_id=t,location=place,timeline=era,cast=[dict(name="A")])
                        for t,place,era in zip("abc","aba","121")])


@patch("truyen_ai.continuity.history",return_value=[])
class Graph(unittest.TestCase):
    def test_return_and_order(self,history):
        p = chapter()
        c.build(SimpleNamespace(number=3),p)
        self.assertEqual(image_dependencies(p,p["jobs"]),dict(a=set(),b=set(),c={"a"}))
        self.assertEqual(c.links(p,"c")[0]["file"],"a.png")
        p["jobs"][0]["approved"]=False
        self.assertFalse(c.links(p,"c")[0]["file"])

    def test_prior_period(self,history):
        history.return_value = [dict(chapter=1,place="a",era="1",id="z",key="1/z",file="old.png",people=["A"])]
        p = chapter()
        c.build(SimpleNamespace(number=4),p)
        self.assertEqual(c.links(p,"a")[0]["file"],"old.png")
        self.assertFalse(c.links(p,"b"))
        self.assertFalse(image_dependencies(p,p["jobs"])["a"])

    def test_forward_reference(self,history):
        with self.assertRaises(StoryError):
            c.build(SimpleNamespace(number=3),chapter(),dict(links=[
                dict(target="a",source="c",keep="axis",change="")]))
