import unittest
from offline_kit.tile_geometry import clip_line, coastal_land

class TileGeometryTests(unittest.TestCase):
    def test_clipping_keeps_crossings_and_disjoint_pieces(self):
        self.assertEqual(clip_line([[-1,.5],[2,.5]],(0,0,1,1)), [[[0,.5],[1,.5]]])
        self.assertEqual(clip_line([[-1,-1],[-2,-2]],(0,0,1,1)), [])
        self.assertEqual(len(clip_line([[0,.2],[2,.2],[2,.8],[0,.8]],(0,0,1,1))),2)

    def test_directed_coast_closes_land_on_left(self):
        rings=coastal_land([[[.5,-1],[.5,2]]],(0,0,1,1))
        self.assertEqual(rings,[[[.5,0],[.5,1],[0,1],[0,0],[.5,0]]])

    def test_fragment_order_does_not_create_shoreline_gaps(self):
        lines=[[[.5,.5],[.5,2]],[[.5,-1],[.5,.5]]]
        self.assertEqual(coastal_land(lines,(0,0,1,1)),coastal_land(list(reversed(lines)),(0,0,1,1)))

    def test_incomplete_coast_is_not_filled(self):
        self.assertIsNone(coastal_land([[[.5,.5],[.5,2]]],(0,0,1,1)))

    def test_two_banks_form_separate_land_polygons(self):
        rings=coastal_land([[[.25,-1],[.25,2]],[[.75,2],[.75,-1]]],(0,0,1,1))
        self.assertEqual(len(rings),2)
        self.assertTrue(all(r[0]==r[-1] for r in rings))

    def test_closed_island_and_unsupported_hole(self):
        island=[[.2,.2],[.8,.2],[.8,.8],[.2,.8],[.2,.2]]
        self.assertEqual(coastal_land([island],(0,0,1,1)),[island])
        self.assertIsNone(coastal_land([list(reversed(island))],(0,0,1,1)))

    def test_polygon_clipping_preserves_holes_and_bounds(self):
        from offline_kit.tile_geometry import clip_polygon
        shape={'type':'Polygon','coordinates':[[[-2,-2],[2,-2],[2,2],[-2,2],[-2,-2]],[[.2,.2],[.2,.4],[.4,.4],[.4,.2],[.2,.2]]]}
        clipped=clip_polygon(shape,(0,0,1,1))
        self.assertEqual(len(clipped['coordinates'][0]),2)
        self.assertEqual(clipped['coordinates'][0][1],shape['coordinates'][1])
        self.assertTrue(all(0<=v<=1 for ring in clipped['coordinates'][0] for p in ring for v in p))
        self.assertEqual(clip_polygon(shape,(3,3,4,4))['coordinates'],[])

    def test_large_river_clips_below_tile_budget(self):
        from offline_kit.tile_geometry import clip_polygon
        from offline_kit.atlanta_tiles import vertices
        lower=[[i/100,0] for i in range(2001)]
        upper=[[i/100,1] for i in reversed(range(2001))]
        shape={'type':'Polygon','coordinates':[lower+upper+[lower[0]]]}
        self.assertGreater(vertices(shape['coordinates']),1250)
        clipped=clip_polygon(shape,(10,-1,11,2))
        self.assertTrue(clipped['coordinates'])
        self.assertLess(vertices(clipped['coordinates']),1250)
