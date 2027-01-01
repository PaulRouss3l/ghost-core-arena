package com.ghostcorearena.run;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.characters.SkillSpecAPI;
import com.fs.starfarer.api.combat.ShipAPI.HullSize;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.combat.ShipHullSpecAPI.ShipTypeHints;
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.impl.campaign.ids.HullMods;
import com.fs.starfarer.api.impl.campaign.ids.Skills;
import com.ghostcorearena.net.Ruleset;
import com.ghostcorearena.rules.HullFacts;
import com.ghostcorearena.rules.PoolShip;
import com.ghostcorearena.rules.Rarity;
import com.ghostcorearena.rules.ShipPool;
import com.ghostcorearena.rules.ShopRules;
import com.ghostcorearena.util.GCALog;

/**
 * Reads the installed hulls and officer skills. Holds the Ship Pool and the Shop's rules: the server's once it has
 * sent them, else those built into the mod.
 */
public final class GameHulls {
    private GameHulls() {}

    /** Plain data. Hulls do not change while the game runs, so it is built once. */
    private static ShipPool pool;
    private static Ruleset ruleset;

    public static ShipPool pool() {
        if (pool == null) setPool(ShipPool.build(facts(), Map.of()), "built-in");
        return pool;
    }

    private static void setPool(ShipPool p, String source) {
        pool = p;
        StringBuilder split = new StringBuilder();
        for (Rarity r : Rarity.values()) split.append(r.ordinal() == 0 ? "" : "/").append(pool.of(r).size());
        GCALog.info("Ship Pool: " + pool.size() + " hulls (" + split + "), " + source + " numbers");
    }

    /** From now on, new Runs use the server's numbers. They must be for the installed mods. */
    public static void use(Ruleset r) {
        ruleset = r;
        setPool(new ShipPool(installed(r.ships)), "server");
    }

    /** What the server sent last, or null. */
    public static Ruleset ruleset() {
        return ruleset;
    }

    /** The Shop's rules for a new Run. */
    public static ShopRules rules() {
        return ruleset == null ? ShopRules.builtIn() : ruleset.shop;
    }

    /** These ships without the ones whose mod is gone. */
    static List<PoolShip> installed(Collection<PoolShip> ships) {
        List<PoolShip> l = new ArrayList<>();
        for (PoolShip s : ships) {
            if (Global.getSettings().doesVariantExist(s.variantId)) {
                l.add(s);
                continue;
            }
            List<String> others = variants(s.hullId);
            if (!others.isEmpty()) l.add(new PoolShip(s.hullId, others.get(0), s.rarity, s.dp));
        }
        return l;
    }

    /** The variant an opponent's ship flies with, or null when its mod is gone. */
    public static String variant(String hullId) {
        PoolShip p = pool().get(hullId);
        if (p != null) return p.variantId;
        // The Arena stopped selling this hull after the fleet was recorded.
        List<String> variants = variants(hullId);
        return variants.isEmpty() ? null : variants.get(0);
    }

    public static List<HullFacts> facts() {
        List<HullFacts> l = new ArrayList<>();
        for (ShipHullSpecAPI h : Global.getSettings().getAllShipHullSpecs()) {
            if (h.isDefaultDHull()) continue;
            Set<String> hints = new HashSet<>();
            for (ShipTypeHints hint : h.getHints()) hints.add(hint.name());
            boolean ship = h.getHullSize() != HullSize.FIGHTER && !hints.contains("STATION") && !hints.contains("MODULE");
            l.add(new HullFacts(h.getHullId(), baseId(h), h.getFleetPoints(), Math.round(h.getSuppliesToRecover()),
                    h.getRarity(), ship, h.isBuiltInMod(HullMods.AUTOMATED), h.getTags(), hints,
                    ship ? variants(h.getHullId()) : List.of()));
        }
        return l;
    }

    private static String baseId(ShipHullSpecAPI h) {
        return h.getBaseHullId() == null ? h.getHullId() : h.getBaseHullId();
    }

    /** Undamaged variants, the ones meant for fleets first, then by id so that every game agrees. */
    private static List<String> variants(String hullId) {
        // Checked first, because get() adds an empty list for an unknown hull.
        if (!Global.getSettings().getHullIdToVariantListMap().containsKey(hullId)) return List.of();
        List<String> ids = Global.getSettings().getHullIdToVariantListMap().get(hullId);
        List<String> goal = new ArrayList<>();
        List<String> others = new ArrayList<>();
        for (String id : ids) {
            ShipVariantAPI v = Global.getSettings().getVariant(id);
            if (v == null || v.isEmptyHullVariant() || !v.isStockVariant() || v.hasDMods()) continue;
            (v.isGoalVariant() ? goal : others).add(id);
        }
        goal.sort(null);
        others.sort(null);
        goal.addAll(others);
        return goal;
    }

    /** The base hulls of the ships a faction knows. */
    public static Set<String> baseHulls(Collection<String> knownShips) {
        Set<String> ids = new HashSet<>();
        for (String id : knownShips) {
            ShipHullSpecAPI h = Global.getSettings().getHullSpec(id);
            if (h != null) ids.add(baseId(h));
        }
        return ids;
    }

    /** Skills an officer can have, in a fixed order. */
    public static List<String> officerSkills() {
        List<String> ids = new ArrayList<>();
        for (String id : Global.getSettings().getSortedSkillIds()) {
            SkillSpecAPI s = Global.getSettings().getSkillSpec(id);
            if (s == null || s.isAptitudeEffect() || !s.isCombatOfficerSkill() || s.hasTag(Skills.TAG_NPC_ONLY)
                    || s.hasTag(Skills.TAG_AI_CORE_ONLY) || s.hasTag(Skills.TAG_DEPRECATED)
                    || s.hasTag(Skills.TAG_PLAYER_ONLY)) {
                continue;
            }
            ids.add(id);
        }
        return ids;
    }
}
