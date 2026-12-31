package com.ghostcorearena.rules;

import java.util.List;
import java.util.Set;

/** What the game says about one hull. The mod reports it; the rules only read it. */
public final class HullFacts {
    public final String id;
    /** Hull a skin derives from, or the hull's own id. */
    public final String baseId;
    /** {@code fleet pts} column: the fleet generator's strength value, which sets the Rarity. */
    public final int fleetPoints;
    /** {@code supplies/rec} column: what the game calls deployment points. */
    public final int deployPoints;
    /** {@code rarity} column, 1 when empty. */
    public final float rarityColumn;
    /** False for fighters, stations and ship modules. */
    public final boolean ship;
    public final boolean automated;
    public final Set<String> tags;
    public final Set<String> hints;
    /** Stock variant ids, best choice first. */
    public final List<String> variants;

    public HullFacts(String id, String baseId, int fleetPoints, int deployPoints, float rarityColumn, boolean ship,
                     boolean automated, Set<String> tags, Set<String> hints, List<String> variants) {
        this.id = id;
        this.baseId = baseId;
        this.fleetPoints = fleetPoints;
        this.deployPoints = deployPoints;
        this.rarityColumn = rarityColumn;
        this.ship = ship;
        this.automated = automated;
        this.tags = Set.copyOf(tags);
        this.hints = Set.copyOf(hints);
        this.variants = List.copyOf(variants);
    }
}
