package com.ghostcorearena.combat;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.lwjgl.util.vector.Vector2f;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.combat.BaseEveryFrameCombatPlugin;
import com.fs.starfarer.api.combat.CombatEngineAPI;
import com.fs.starfarer.api.combat.CombatFleetManagerAPI;
import com.fs.starfarer.api.combat.ShipAPI;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.input.InputEventAPI;
import com.fs.starfarer.api.mission.FleetSide;
import com.ghostcorearena.net.FightStats;

/**
 * The Arena's rules during a battle: everything is deployed, nobody retreats, and after 10 minutes the side with
 * the larger share of its DP still alive wins.
 */
final class FightReferee extends BaseEveryFrameCombatPlugin {
    private static final float TIME_LIMIT = 600f;
    /** Lets both sides deploy their full DP Limit whatever the battle size setting. */
    private static final int NO_DP_CAP = 10000;
    /** If the player closed the deployment screen without a ship, everything still comes in after this. */
    private static final float DEPLOY_GRACE = 3f;
    private static final float SPACING = 700f;
    private static final int SHIPS_PER_LINE = 8;

    private final Side player;
    private final Side enemy;
    private CombatEngineAPI engine;
    private boolean deployed;
    private boolean timeUp;
    private float left = TIME_LIMIT;

    /** One fleet's ships and what is left of them. */
    private static final class Side {
        /** In the order of the Run fleet, with what each did. */
        final Map<FleetMemberAPI, FightStats.Ship> ships;
        final float totalDp;
        /** Ships of this fleet that are out of the fight. */
        final Set<FleetMemberAPI> lost = new HashSet<>();
        float share = 1f;

        Side(Map<FleetMemberAPI, FightStats.Ship> ships) {
            this.ships = ships;
            float dp = 0f;
            for (FleetMemberAPI m : ships.keySet()) dp += m.getUnmodifiedDeploymentPointsCost();
            totalDp = dp;
        }

        /** A ship that left the map counts as lost. */
        void update(CombatFleetManagerAPI manager) {
            lost.clear();
            lost.addAll(manager.getDestroyedCopy());
            lost.addAll(manager.getDisabledCopy());
            lost.addAll(manager.getRetreatedCopy());
            float dp = 0f;
            for (FleetMemberAPI m : ships.keySet()) if (!lost.contains(m)) dp += m.getUnmodifiedDeploymentPointsCost();
            share = dp / totalDp;
        }

        int percent() {
            return Math.round(100f * share);
        }

        FightOutcome.Fleet outcome(Side other) {
            List<FightOutcome.Ship> l = new ArrayList<>();
            ships.forEach((m, s) -> l.add(new FightOutcome.Ship(m, s)));
            return new FightOutcome.Fleet(percent(), l,
                    FightStats.unexplained(new ArrayList<>(ships.values()), new ArrayList<>(other.ships.values())));
        }
    }

    /** Both fleets in order, with an empty record for each ship. */
    FightReferee(Map<FleetMemberAPI, FightStats.Ship> player, Map<FleetMemberAPI, FightStats.Ship> enemy) {
        this.player = new Side(player);
        this.enemy = new Side(enemy);
    }

    /** @param gameSaysWon the game's own verdict, for a battle the player left before its end */
    boolean playerWon(boolean gameSaysWon) {
        if (timeUp) return player.share > enemy.share;
        if (player.share <= 0f) return false;
        return enemy.share <= 0f || gameSaysWon;
    }

    FightOutcome outcome(boolean won, String opponentName) {
        FightStats stats = new FightStats();
        stats.seconds = Math.round(TIME_LIMIT - Math.max(0f, left));
        stats.timeUp = timeUp;
        for (Side side : List.of(player, enemy)) side.ships.forEach((m, s) -> s.lost = side.lost.contains(m));
        stats.player.addAll(player.ships.values());
        stats.opponent.addAll(enemy.ships.values());
        return new FightOutcome(won, opponentName, player.outcome(enemy), enemy.outcome(player), stats);
    }

    String summary() {
        return (timeUp ? "time is up, " : "") + player.percent() + "% of your fleet left against " + enemy.percent() + "%";
    }

    @Override
    public void init(CombatEngineAPI engine) {
        this.engine = engine;
        engine.getListenerManager().addListener(new DamageLog(player.ships, enemy.ships));
        liftDpCap();
    }

    @Override
    public void advance(float amount, List<InputEventAPI> events) {
        if (engine == null || timeUp) return;
        CombatFleetManagerAPI own = engine.getFleetManager(FleetSide.PLAYER);
        CombatFleetManagerAPI other = engine.getFleetManager(FleetSide.ENEMY);
        if (!deployed) {
            liftDpCap();
            if (engine.getCombatUI() == null || engine.getCombatUI().isShowingDeploymentDialog()) return;
            if (own.getDeployedCopy().isEmpty() && engine.getTotalElapsedTime(false) < DEPLOY_GRACE) return;
            deployRest(own, -1f, 90f);
            deployRest(other, 1f, 270f);
            own.getTaskManager(false).setPreventFullRetreat(true);
            deployed = true;
        }
        player.update(own);
        enemy.update(other);
        if (engine.isPaused() || engine.isCombatOver()) return;
        left -= amount;
        engine.maintainStatusForPlayerShip(this, Global.getSettings().getSpriteName("ui", "icon_tactical_cr_neutral"),
                "Time left " + clock(), "You " + player.percent() + "%, opponent " + enemy.percent() + "%", false);
        if (left > 0f || player.share <= 0f || enemy.share <= 0f) return;
        timeUp = true;
        engine.endCombat(2f, player.share > enemy.share ? FleetSide.PLAYER : FleetSide.ENEMY);
    }

    private void liftDpCap() {
        engine.setMaxFleetPoints(FleetSide.PLAYER, NO_DP_CAP);
        engine.setMaxFleetPoints(FleetSide.ENEMY, NO_DP_CAP);
    }

    /** Brings in the ships still in reserve, in lines behind the others. */
    private void deployRest(CombatFleetManagerAPI manager, float edge, float facing) {
        int i = 0;
        for (FleetMemberAPI m : manager.getReservesCopy()) {
            float x = (i % SHIPS_PER_LINE - (SHIPS_PER_LINE - 1) / 2f) * SPACING;
            float y = edge * (engine.getMapHeight() / 2f - 1000f - SPACING * (i / SHIPS_PER_LINE));
            ShipAPI ship = manager.spawnFleetMember(m, new Vector2f(x, y), facing, 1.5f);
            manager.removeFromReserves(m);
            if (m.isFlagship() && manager.getOwner() == 0) engine.setPlayerShipExternal(ship);
            i++;
        }
    }

    private String clock() {
        int s = Math.max(0, (int) Math.ceil(left));
        return s / 60 + ":" + (s % 60 < 10 ? "0" : "") + s % 60;
    }
}
