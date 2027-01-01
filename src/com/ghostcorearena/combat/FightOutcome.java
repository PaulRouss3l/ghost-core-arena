package com.ghostcorearena.combat;

import java.util.ArrayList;
import java.util.List;

import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.ghostcorearena.net.FightStats;

/** How a fight ended, for the result screen. Never saved, except for its {@link #stats}. */
public final class FightOutcome {
    public final boolean won;
    public final String opponentName;
    public final Fleet player;
    public final Fleet opponent;
    public final FightStats stats;

    /** One side after the fight. */
    public static final class Fleet {
        /** Share of its DP still alive. */
        public final int percent;
        /** The most damage dealt first. */
        public final List<Ship> ships;
        /** Damage to the other side that no ship of this one is known to have dealt. */
        public final double unexplained;

        Fleet(int percent, List<Ship> ships, double unexplained) {
            this.percent = percent;
            this.ships = new ArrayList<>(ships);
            this.ships.sort((a, b) -> Double.compare(b.stats.dealt.total(), a.stats.dealt.total()));
            this.unexplained = unexplained;
        }
    }

    public static final class Ship {
        public final FleetMemberAPI member;
        public final FightStats.Ship stats;

        Ship(FleetMemberAPI member, FightStats.Ship stats) {
            this.member = member;
            this.stats = stats;
        }
    }

    FightOutcome(boolean won, String opponentName, Fleet player, Fleet opponent, FightStats stats) {
        this.won = won;
        this.opponentName = opponentName;
        this.player = player;
        this.opponent = opponent;
        this.stats = stats;
    }
}
