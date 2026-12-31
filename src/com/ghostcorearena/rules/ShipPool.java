package com.ghostcorearena.rules;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;

/** Every hull the Shop can offer, by Rarity. Built from hull facts plus the server's overrides. */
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
        Map<String, HullFacts> all = new HashMap<>();
        for (HullFacts f : facts) all.put(f.id, f);
        List<PoolShip> ships = new ArrayList<>();
        for (HullFacts f : facts) {
            HullOverride own = overrides.get(f.id);
            HullOverride base = overrides.get(f.baseId);
            if ((own != null && own.exclude) || (base != null && base.exclude)) continue;
            String variant = own != null && own.variantId != null ? own.variantId
                    : f.variants.isEmpty() ? null : f.variants.get(0);
            if (variant == null || !sellable(f)) continue;
            Rarity rarity = own != null && own.rarity != null ? own.rarity
                    : base != null && base.rarity != null ? base.rarity
                    : rarityOf(all.getOrDefault(f.baseId, f));
            ships.add(new PoolShip(f.id, variant, rarity, f.deployPoints));
        }
        return new ShipPool(ships);
    }

    private static boolean sellable(HullFacts f) {
        return f.ship && !f.automated && f.deployPoints > 0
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
