package com.ghostcorearena.rules;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;

/**
 * Hulls by Rarity: every one the Arena sells, built from hull facts plus the server's overrides, or the Run Pool
 * drawn from it.
 */
public final class ShipPool {

    /** Hulls that are never sold: restricted, boss, story and automated ones. */
    private static final Set<String> EXCLUDED_TAGS = Set.of("restricted", "derelict", "remnant", "threat",
            "dweller", "monster", "omega", "no_dealer");
    private static final Set<String> EXCLUDED_HINTS = Set.of("MODULE", "STATION", "HIDE_IN_CODEX");
    private static final String D_HULL_SUFFIX = "_default_D";

    private final Map<String, PoolShip> byId = new TreeMap<>();
    private final Map<Rarity, List<PoolShip>> byRarity = new EnumMap<>(Rarity.class);

    public ShipPool(Collection<PoolShip> ships) {
        for (Rarity r : Rarity.values()) byRarity.put(r, new ArrayList<>());
        for (PoolShip s : ships) byId.put(s.hullId, s);
        // Sorted by id, so that one seed gives one Shop whatever order the hulls came in.
        for (PoolShip s : byId.values()) byRarity.get(s.rarity).add(s);
    }

    public static ShipPool build(Collection<HullFacts> facts, Map<String, HullOverride> overrides) {
        List<PoolShip> ships = new ArrayList<>();
        for (HullFacts f : facts) {
            HullOverride own = overrides.get(f.id);
            if (own != null && own.exclude) continue;
            String variant = own != null && own.variantId != null ? own.variantId
                    : f.variants.isEmpty() ? null : f.variants.get(0);
            if (variant == null || !sellable(f)) continue;
            Rarity rarity = own != null && own.rarity != null ? own.rarity
                    : rarityOf(f);
            ships.add(new PoolShip(f.id, variant, rarity, f.deployPoints));
        }
        return new ShipPool(ships);
    }

    private static boolean sellable(HullFacts f) {
        // Skins are left out: they would make Merges rarer and popular hulls more common.
        return f.ship && !f.automated && f.deployPoints > 0 && f.id.equals(f.baseId)
                && !f.id.endsWith(D_HULL_SUFFIX)
                && Collections.disjoint(f.tags, EXCLUDED_TAGS)
                && Collections.disjoint(f.hints, EXCLUDED_HINTS)
                && (!f.hints.contains("CIVILIAN") || f.hints.contains("COMBAT"));
    }

    /** The formula, before overrides. */
    static Rarity rarityOf(HullFacts f) {
        int fp = f.fleetPoints;
        Rarity base = fp <= 6 ? Rarity.COMMON : fp <= 11 ? Rarity.UNCOMMON : fp <= 17 ? Rarity.RARE
                : fp <= 24 ? Rarity.EPIC : Rarity.LEGENDARY;
        int steps = 0;
        if (f.tags.contains("rare_bp")) steps++;
        if (f.rarityColumn < 1f) steps++;
        return base.up(steps);
    }

    /**
     * The Run Pool: a few hulls per Rarity, so that copies turn up however many ships the mods add. It always has
     * the starting ship. In each class the faction's hulls fill their places first, then any hull can come.
     */
    public ShipPool drawForRun(PoolShip starting, Collection<String> factionHulls, ShopRules rules, Random random) {
        List<PoolShip> drawn = new ArrayList<>();
        for (Rarity r : Rarity.values()) {
            List<PoolShip> left = new ArrayList<>(byRarity.get(r));
            Collections.shuffle(left, random);
            List<PoolShip> chosen = new ArrayList<>();
            if (left.remove(starting)) chosen.add(starting);
            for (PoolShip s : left) {
                if (chosen.size() < rules.poolFromFaction && factionHulls.contains(s.hullId)) chosen.add(s);
            }
            left.removeAll(chosen);
            int missing = Math.min(rules.poolSize - chosen.size(), left.size());
            chosen.addAll(left.subList(0, missing));
            drawn.addAll(chosen);
        }
        return new ShipPool(drawn);
    }

    /** The part of this pool with these hulls. Unknown ids are skipped: their mod may be gone. */
    public ShipPool only(Collection<String> hullIds) {
        List<PoolShip> l = new ArrayList<>();
        for (String id : hullIds) if (byId.containsKey(id)) l.add(byId.get(id));
        return new ShipPool(l);
    }

    public List<String> hullIds() {
        return new ArrayList<>(byId.keySet());
    }

    public List<PoolShip> ships() {
        return new ArrayList<>(byId.values());
    }

    /** The ship for this hull, or null when the hull is not in the pool. */
    public PoolShip get(String hullId) {
        return byId.get(hullId);
    }

    public List<PoolShip> of(Rarity rarity) {
        return Collections.unmodifiableList(byRarity.get(rarity));
    }

    public int size() {
        return byId.size();
    }

    /** A random hull of this class. An empty class falls back to the nearest one below, else above. */
    public PoolShip pick(Rarity wanted, Random random) {
        for (int i = wanted.ordinal(); i >= 0; i--) {
            List<PoolShip> l = byRarity.get(Rarity.values()[i]);
            if (!l.isEmpty()) return l.get(random.nextInt(l.size()));
        }
        for (int i = wanted.ordinal() + 1; i < Rarity.values().length; i++) {
            List<PoolShip> l = byRarity.get(Rarity.values()[i]);
            if (!l.isEmpty()) return l.get(random.nextInt(l.size()));
        }
        throw new IllegalStateException("The Ship Pool is empty");
    }

    /**
     * The Run's first ship: Uncommon, else Common, else Rare, among the faction's hulls. Null when the
     * faction has none, and then it must not be offered.
     */
    public PoolShip pickStartingShip(Collection<String> factionHulls, Random random) {
        for (Rarity r : new Rarity[] {Rarity.UNCOMMON, Rarity.COMMON, Rarity.RARE}) {
            List<PoolShip> l = new ArrayList<>();
            for (PoolShip s : byRarity.get(r)) if (factionHulls.contains(s.hullId)) l.add(s);
            if (!l.isEmpty()) return l.get(random.nextInt(l.size()));
        }
        return null;
    }
}
