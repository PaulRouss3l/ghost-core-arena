package com.ghostcorearena.combat;

import com.fs.starfarer.api.combat.BaseHullMod;
import com.fs.starfarer.api.combat.MutableShipStatsAPI;
import com.fs.starfarer.api.combat.ShipAPI;
import com.fs.starfarer.api.combat.ShipAPI.HullSize;
import com.ghostcorearena.rules.StarBonus;

/** What a merged ship gains from its Star Level. One hullmod per level, only on the ships of a fight. */
public final class StarHullMod extends BaseHullMod {
    private static final String TWO = "gca_star_2";
    private static final String THREE = "gca_star_3";

    /** The hullmod of a Star Level above 1. */
    static String id(int stars) {
        return stars == 2 ? TWO : THREE;
    }

    private int stars() {
        return spec.getId().equals(TWO) ? 2 : 3;
    }

    @Override
    public void applyEffectsBeforeShipCreation(HullSize size, MutableShipStatsAPI stats, String id) {
        int toughness = StarBonus.toughness(stars());
        stats.getHullBonus().modifyPercent(id, toughness);
        stats.getArmorBonus().modifyPercent(id, toughness);
        stats.getFluxCapacity().modifyPercent(id, toughness);
        stats.getFluxDissipation().modifyPercent(id, toughness);
        addDamage(stats, id);
    }

    /** Otherwise a merged carrier would gain little. */
    @Override
    public void applyEffectsToFighterSpawnedByShip(ShipAPI fighter, ShipAPI ship, String id) {
        MutableShipStatsAPI stats = fighter.getMutableStats();
        // Its hull is already set, so it takes less damage instead.
        float taken = 1f / (1f + StarBonus.toughness(stars()) / 100f);
        stats.getHullDamageTakenMult().modifyMult(id, taken);
        stats.getArmorDamageTakenMult().modifyMult(id, taken);
        stats.getShieldDamageTakenMult().modifyMult(id, taken);
        addDamage(stats, id);
    }

    /** Beams are energy weapons, and count once. */
    private void addDamage(MutableShipStatsAPI stats, String id) {
        int damage = StarBonus.damage(stars());
        stats.getBallisticWeaponDamageMult().modifyPercent(id, damage);
        stats.getEnergyWeaponDamageMult().modifyPercent(id, damage);
        stats.getMissileWeaponDamageMult().modifyPercent(id, damage);
    }

    @Override
    public String getDescriptionParam(int index, HullSize size) {
        if (index == 0) return StarBonus.toughness(stars()) + "%";
        return index == 1 ? StarBonus.damage(stars()) + "%" : null;
    }
}
