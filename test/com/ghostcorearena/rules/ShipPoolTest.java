package com.ghostcorearena.rules;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ShipPoolTest {
    private static HullFacts hull(String id, String base, int fp, float rarity, Set<String> tags, Set<String> hints) {
        return new HullFacts(id, base, fp, 10, rarity, true, false, tags, hints, List.of(id + "_Standard"));
    }

    @Test
    void vanillaSplitMatchesTheDesign() {
        int[] expected = {10, 13, 10, 13, 13};
        for (Rarity r : Rarity.values()) assertEquals(expected[r.ordinal()], Vanilla.POOL.of(r).size(), r.name());
    }

    @Test
    void vanillaExamples() {
        Map<String, Rarity> expected = Map.of("wolf", Rarity.COMMON, "omen", Rarity.UNCOMMON,
                "monitor", Rarity.UNCOMMON, "vanguard", Rarity.RARE, "scarab", Rarity.RARE,
                "tempest", Rarity.EPIC, "aurora", Rarity.EPIC, "hyperion", Rarity.LEGENDARY,
                "paragon", Rarity.LEGENDARY);
        expected.forEach((id, r) -> assertEquals(r, Vanilla.POOL.get(id).rarity, id));
        for (String id : List.of("tarsus", "radiant", "ziggurat", "guardian", "tesseract", "shuttlepod")) {
            assertNull(Vanilla.POOL.get(id), id);
        }
    }

    @Test
    void dpIsTheDeploymentCostNotTheFleetPoints() {
        assertEquals(30, Vanilla.POOL.get("aurora").dp);
        assertEquals(60, Vanilla.POOL.get("paragon").dp);
    }

    @Test
    void bumpsStackAndStopAtLegendary() {
        assertEquals(Rarity.RARE, ShipPool.rarityOf(hull("a", "a", 5, 0.5f, Set.of("rare_bp"), Set.of())));
        assertEquals(Rarity.LEGENDARY, ShipPool.rarityOf(hull("a", "a", 24, 0.5f, Set.of("rare_bp"), Set.of())));
    }

    @Test
    void skinsShareTheirBaseHullsRarityAndOverrides() {
        HullFacts base = hull("base", "base", 20, 1f, Set.of(), Set.of());
        HullFacts skin = hull("skin", "base", 5, 1f, Set.of(), Set.of());
        assertEquals(Rarity.EPIC, ShipPool.build(List.of(skin, base), Map.of()).get("skin").rarity);
        Map<String, HullOverride> o = Map.of("base", HullOverride.of(Rarity.COMMON, null));
        assertEquals(Rarity.COMMON, ShipPool.build(List.of(skin, base), o).get("skin").rarity);
        assertEquals(0, ShipPool.build(List.of(skin, base), Map.of("base", HullOverride.excluded())).size());
    }

    @Test
    void overrideCanChooseTheVariant() {
        HullFacts h = hull("h", "h", 5, 1f, Set.of(), Set.of());
        ShipPool pool = ShipPool.build(List.of(h), Map.of("h", HullOverride.of(null, "h_Elite")));
        assertEquals("h_Elite", pool.get("h").variantId);
        assertEquals(Rarity.COMMON, pool.get("h").rarity);
    }

    @Test
    void armedCiviliansStayAndDamagedHullsGo() {
        List<HullFacts> l = List.of(hull("armed", "armed", 5, 1f, Set.of(), Set.of("CIVILIAN", "COMBAT")),
                hull("liner", "liner", 5, 1f, Set.of(), Set.of("CIVILIAN")),
                hull("wolf_default_D", "wolf_default_D", 5, 1f, Set.of(), Set.of()));
        ShipPool pool = ShipPool.build(l, Map.of());
        assertEquals(1, pool.size());
        assertNotNull(pool.get("armed"));
    }

    @Test
    void emptyClassFallsBackBelowThenAbove() {
        PoolShip common = new PoolShip("c", "c", Rarity.COMMON, 5);
        PoolShip epic = new PoolShip("e", "e", Rarity.EPIC, 5);
        Random random = new Random(1);
        assertSame(common, new ShipPool(List.of(common, epic)).pick(Rarity.RARE, random));
        assertSame(epic, new ShipPool(List.of(epic)).pick(Rarity.COMMON, random));
    }

    @Test
    void startingShipFallsBackThenGivesUp() {
        Random random = new Random(1);
        assertEquals("omen", Vanilla.POOL.pickStartingShip(List.of("omen", "wolf", "falcon"), random).hullId);
        assertEquals("wolf", Vanilla.POOL.pickStartingShip(List.of("wolf", "falcon"), random).hullId);
        assertEquals("falcon", Vanilla.POOL.pickStartingShip(List.of("falcon", "paragon"), random).hullId);
        assertNull(Vanilla.POOL.pickStartingShip(List.of("paragon"), random));
    }

    @Test
    void everyStartingShipFitsTheFirstDpLimit() {
        for (PoolShip s : Vanilla.POOL.of(Rarity.UNCOMMON)) {
            assertTrue(s.dp <= ShopRules.builtIn().dpLimit(1), s.hullId);
        }
    }
}
