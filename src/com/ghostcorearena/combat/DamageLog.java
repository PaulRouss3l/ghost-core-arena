package com.ghostcorearena.combat;

import java.util.IdentityHashMap;
import java.util.Map;

import com.fs.starfarer.api.combat.BeamAPI;
import com.fs.starfarer.api.combat.CombatEntityAPI;
import com.fs.starfarer.api.combat.DamagingProjectileAPI;
import com.fs.starfarer.api.combat.ShipAPI;
import com.fs.starfarer.api.combat.listeners.ApplyDamageResultAPI;
import com.fs.starfarer.api.combat.listeners.DamageListener;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.ghostcorearena.net.FightStats.Ship;

/** Adds up the damage between the ships of a fight. The game calls it after each hit. */
final class DamageLog implements DamageListener {
    private final Map<FleetMemberAPI, Ship> player;
    private final Map<FleetMemberAPI, Ship> opponent;
    /** What was left of each ship and module after the last hit. */
    private final Map<ShipAPI, Float> hull = new IdentityHashMap<>();

    DamageLog(Map<FleetMemberAPI, Ship> player, Map<FleetMemberAPI, Ship> opponent) {
        this.player = player;
        this.opponent = opponent;
    }

    @Override
    public void reportDamageApplied(Object source, CombatEntityAPI target, ApplyDamageResultAPI result) {
        if (!(target instanceof ShipAPI)) return;
        ShipAPI ship = (ShipAPI) target;
        if (ship.isFighter()) return;
        FleetMemberAPI member = member(ship);
        Ship victim = find(member);
        if (victim == null) return;

        float before = hull.getOrDefault(ship, ship.getMaxHitpoints());
        // A wreck can still be hit.
        if (before <= 0f) return;
        float after = ship.getHitpoints();
        hull.put(ship, after);
        float toHull = result.getDamageToHull();
        float toShields = result.getDamageToShields();
        float toArmor = result.getTotalDamageToArmor();
        victim.hardestHit = Math.max(victim.hardestHit, Math.max(toHull, Math.max(toShields, toArmor)));
        // The game reports the whole last hit, however little hull there was left to lose.
        if (after <= 0f) toHull = Math.min(toHull, before);
        victim.taken.add(toShields, toArmor, toHull, result.getEmpDamage());

        FleetMemberAPI dealer = member(shipOf(source));
        Ship attacker = find(dealer);
        if (attacker == null || player.containsKey(dealer) == player.containsKey(member)) return;
        attacker.dealt.add(toShields, toArmor, toHull, result.getEmpDamage());
    }

    private Ship find(FleetMemberAPI m) {
        Ship s = player.get(m);
        return s != null ? s : opponent.get(m);
    }

    private static ShipAPI shipOf(Object source) {
        if (source instanceof ShipAPI) return (ShipAPI) source;
        if (source instanceof DamagingProjectileAPI) return ((DamagingProjectileAPI) source).getSource();
        if (source instanceof BeamAPI) return ((BeamAPI) source).getSource();
        return null;
    }

    /** Fighters count for their carrier, and modules for their ship. */
    private static FleetMemberAPI member(ShipAPI ship) {
        if (ship == null) return null;
        if (ship.isFighter() && ship.getWing() != null && ship.getWing().getSourceShip() != null) {
            ship = ship.getWing().getSourceShip();
        }
        if (ship.getParentStation() != null) ship = ship.getParentStation();
        return ship.getFleetMember();
    }
}
