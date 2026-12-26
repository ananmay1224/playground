"""Chain assembly (atlas/assemble.py). A toy bread chain on the test layout."""
import unittest

from atlas.assemble import assemble, report, to_dict
from atlas.graph import Atlas
from test_atlas import make

MATERIALS = """
- {id: bread, name: Bread}
- {id: flour, name: Flour}
- {id: wheat, name: Wheat}
- {id: yeast, name: Yeast}
- {id: starter, name: Sourdough starter}
- {id: power, name: Electricity, utility: true}
- {id: pastry, name: Pastry}
- {id: oven, name: Oven}
"""
INPUTS = """
- {from: flour, to: bread, cost_share: {value: 0.3, basis: bom_cost, denominator: bread cost, source: s1}}
- {from: yeast, to: bread, alt_group: leaven, cost_share: {value: 0.02, basis: bom_cost, denominator: bread cost, source: s1}}
- {from: starter, to: bread, alt_group: leaven}
- {from: power, to: bread}
- {from: wheat, to: flour}
- {from: flour, to: pastry}
"""
FACILITIES = """
- {id: mill-1, name: Mill 1, country: JP, operators: [{company: a}]}
- {id: mill-2, name: Mill 2, country: US, operators: [{company: b}]}
"""
SITES = """
- {material: bread, company: a, alt_choice: yeast}
- {material: bread, country: TW, alt_choice: starter}
- {material: flour, facility: mill-1}
- {material: flour, facility: mill-2}
- {material: wheat, country: US}
- {material: wheat, company: b}
- {material: yeast, company: a}
"""


def bread(extra=None, sites=SITES):
    files = {"edges/input_of.yaml": INPUTS, "facilities.yaml": FACILITIES}
    files.update(extra or {})
    ds = make(sites, materials=MATERIALS, files=files)
    assert not ds.errors, ds.errors
    return Atlas(ds)


class TestAssemble(unittest.TestCase):
    def test_walks_the_recipe_and_masks_other_uses(self):
        atlas = bread()
        c = assemble(atlas, "bread")
        self.assertEqual(set(c.materials), {"bread", "flour", "yeast", "starter", "wheat"})
        self.assertEqual(c.materials["wheat"].depth, 2)
        # Pastry isn't in the bread chain; flour going into it is "other demand".
        self.assertEqual(c.other_demand["flour"]["uses"], ["pastry"])
        self.assertNotIn("pastry", c.materials)

    def test_utility_left_out_unless_included(self):
        atlas = bread()
        self.assertNotIn("power", assemble(atlas, "bread").materials)
        self.assertEqual(assemble(atlas, "bread").left_out["utility"], 1)
        self.assertIn("power", assemble(atlas, "bread", include=["utility"]).materials)

    def test_alt_group_keeps_every_option_and_who_uses_it(self):
        c = assemble(bread(), "bread")
        self.assertEqual(c.materials["yeast"].alt_group, "leaven")
        self.assertEqual(c.materials["yeast"].users, ["bread@a"])
        self.assertEqual(c.materials["starter"].users, ["bread@TW"])

    def test_depth_and_min_share(self):
        atlas = bread()
        self.assertNotIn("wheat", assemble(atlas, "bread", depth=1).materials)
        c = assemble(atlas, "bread", min_share=0.05)
        self.assertNotIn("yeast", c.materials)
        # No cost share recorded: kept, never guessed away.
        self.assertIn("starter", c.materials)

    def test_place_filter(self):
        c = assemble(bread(), "bread", countries=["US"])
        self.assertEqual(sorted(c.sites), ["flour@mill-2", "wheat@US"])
        # wheat@b has no plants anywhere, so it might be in the US: a gap, not a no.
        self.assertIn("1 producer with no known location", c.coverage["wheat"]["gaps"])
        self.assertIn("no producers in this place", c.coverage["starter"]["gaps"])

    def test_region_group_filter(self):
        regions = {"places/regions.yaml": "- {id: east-asia, name: East Asia, type: group, countries: [JP, TW]}"}
        c = assemble(bread(regions), "bread", regions=["east-asia"])
        self.assertEqual(sorted(c.sites), ["bread@TW", "flour@mill-1"])

    def test_coverage_lists_gaps(self):
        cov = assemble(bread(), "bread").coverage
        self.assertEqual(cov["bread"]["inputs_quantified"], 2)
        self.assertIn("no input quantities", cov["flour"]["gaps"])
        self.assertIn("no inputs recorded", cov["wheat"]["gaps"])
        self.assertIn("no market shares", cov["yeast"]["gaps"])
        self.assertIn("other uses have no demand split", cov["flour"]["gaps"])

    def test_demand_split_fills_other_demand(self):
        mats = MATERIALS.replace(
            "- {id: flour, name: Flour}",
            "- {id: flour, name: Flour, demand_split: [{value: 0.6, basis: volume, denominator: bread, source: s1},"
            " {value: 0.4, basis: volume, denominator: pastry, source: s1}]}")
        ds = make(SITES, materials=mats, files={"edges/input_of.yaml": INPUTS, "facilities.yaml": FACILITIES})
        c = assemble(Atlas(ds), "bread")
        self.assertEqual([r["use"] for r in c.other_demand["flour"]["split"]], ["bread", "pastry"])
        self.assertNotIn("other uses have no demand split", c.coverage["flour"]["gaps"])

    def test_by_product_brings_in_the_coupled_site(self):
        mats = MATERIALS + "- {id: bran, name: Bran}\n"
        inputs = INPUTS + "- {from: bran, to: bread}\n"
        sites = SITES + "- {material: bran, facility: mill-1}\n"
        ds = make(sites, materials=mats, files={
            "edges/input_of.yaml": inputs, "facilities.yaml": FACILITIES,
            "edges/by_product_of.yaml": "- {from: bran@mill-1, to: flour@mill-1, ratio: {value: 0.25, unit: t/t, source: s1}}"})
        self.assertEqual(ds.errors, [])
        c = assemble(Atlas(ds), "bran")
        self.assertEqual([x["site"] for x in c.coupled], ["flour@mill-1"])
        self.assertEqual(c.coupled[0]["ratio"]["value"], 0.25)
        self.assertNotIn("wheat", c.materials)   # the main product's recipe isn't walked

    def test_supply_links_can_cross_the_place_filter(self):
        atlas = bread({"edges/supplies.yaml": "- {from: b, to: a, material: flour}"})
        c = assemble(atlas, "bread", countries=["US"])
        [link] = c.links
        self.assertEqual((link["from_sites"], link["outside"]), (["flour@mill-2"], ["a"]))

    def test_as_of_hides_later_inputs(self):
        inputs = INPUTS + "- {from: oven, to: bread, valid_from: 2030}\n"
        ds = make(SITES, materials=MATERIALS, files={"edges/input_of.yaml": inputs, "facilities.yaml": FACILITIES})
        self.assertIn("oven", assemble(Atlas(ds), "bread").materials)
        self.assertNotIn("oven", assemble(Atlas(ds, "2026-01-01"), "bread").materials)

    def test_report_and_json_render(self):
        atlas = bread()
        c = assemble(atlas, "bread", countries=["US"])
        self.assertIn("Chain for Bread in US", report(atlas, c))
        self.assertEqual(to_dict(c)["root"], "bread")

    def test_real_laptop_chain(self):
        from atlas.load import load
        atlas = Atlas(load())
        c = assemble(atlas, "laptop")
        self.assertIn("polysilicon", c.materials)
        self.assertIn("no inputs recorded", c.coverage["neon-gas"]["gaps"])

    def test_real_food_chains_share_ammonia(self):
        """Bread and eggs share no material with laptops, and share the fertilisers
        (ammonia and potash, for wheat and maize) with each other: one store, two chains."""
        from atlas.load import load
        atlas = Atlas(load())
        bread, eggs = assemble(atlas, "bread"), assemble(atlas, "eggs")
        laptop = set(assemble(atlas, "laptop").materials)
        self.assertFalse(laptop & set(bread.materials))
        self.assertFalse(laptop & set(eggs.materials))
        self.assertEqual(set(bread.materials) & set(eggs.materials), {"ammonia", "natural-gas", "potash"})
        self.assertEqual(bread.other_demand["ammonia"]["uses"], ["maize"])
        self.assertEqual(bread.materials["bakers-yeast"].alt_group, "leavening")
        self.assertNotIn("water", bread.materials)   # a utility, left out by default
        ru = assemble(atlas, "bread", countries=["RU"])
        self.assertEqual({s for s in ru.sites if s.startswith(("wheat@", "salt@", "ammonia@"))},
                         {"wheat@RU", "salt@RU", "ammonia@RU"})


class TestAssemblyChecks(unittest.TestCase):
    def test_alt_choice_must_be_an_option(self):
        ds = make("- {material: bread, company: a, alt_choice: flour}", materials=MATERIALS,
                  files={"edges/input_of.yaml": INPUTS})
        self.assertTrue(any("isn't an alt_group input" in e for e in ds.errors), ds.errors)

    def test_by_product_sites_must_share_a_place(self):
        mats = MATERIALS + "- {id: bran, name: Bran}\n"
        sites = SITES + "- {material: bran, facility: mill-2}\n"
        ds = make(sites, materials=mats, files={
            "facilities.yaml": FACILITIES,
            "edges/by_product_of.yaml": "- {from: bran@mill-2, to: flour@mill-1}"})
        self.assertTrue(any("share neither a plant nor a country" in e for e in ds.errors), ds.errors)

    def test_supplied_material_must_be_used_by_the_buyer(self):
        ds = make(SITES, materials=MATERIALS, files={
            "edges/input_of.yaml": INPUTS, "facilities.yaml": FACILITIES,
            "edges/supplies.yaml": "- {from: b, to: bread@a, material: wheat}"})
        self.assertTrue(any("isn't an input of anything 'bread@a' makes" in e for e in ds.errors), ds.errors)
        # Company a mills flour, so it may buy wheat.
        ok = make(SITES, materials=MATERIALS, files={
            "edges/input_of.yaml": INPUTS, "facilities.yaml": FACILITIES,
            "edges/supplies.yaml": "- {from: b, to: a, material: wheat}"})
        self.assertEqual(ok.errors, [])
        # Equipment isn't consumed, but a buyer whose material depends on it uses it.
        tools = make(SITES + "- {material: oven, company: b}\n", materials=MATERIALS, files={
            "edges/input_of.yaml": INPUTS, "facilities.yaml": FACILITIES,
            "edges/depends_on.yaml": "- {from: bread, to: oven, dependency: equipment}",
            "edges/supplies.yaml": "- {from: b, to: a, material: oven}"})
        self.assertEqual(tools.errors, [])


if __name__ == "__main__":
    unittest.main()
