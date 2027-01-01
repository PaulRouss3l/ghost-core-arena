package com.ghostcorearena.combat;

import java.util.Random;

import com.fs.starfarer.api.combat.BattleCreationContext;
import com.fs.starfarer.api.combat.CombatEngineAPI;
import com.fs.starfarer.api.impl.combat.BattleCreationPluginImpl;
import com.fs.starfarer.api.mission.MissionDefinitionAPI;

/** Battle setup of an Arena fight: empty space, no objectives, no retreat. */
public final class ArenaBattle extends BattleCreationPluginImpl {
    private final ArenaFight fight;

    public ArenaBattle(ArenaFight fight) {
        this.fight = fight;
    }

    @Override
    public void initBattle(BattleCreationContext context, MissionDefinitionAPI loader) {
        context.objectivesAllowed = false;
        context.aiRetreatAllowed = false;
        context.enemyDeployAll = true;
        context.fightToTheLast = true;
        super.initBattle(context, loader);
    }

    /** The vanilla one adds the nebulas, asteroids and planet around the station. */
    @Override
    protected void createMap(Random random) {
        loader.initMap(-width / 2f, width / 2f, -height / 2f, height / 2f);
        loader.setBackgroundSpriteName(context.getPlayerFleet().getContainingLocation().getBackgroundTextureFilename());
        loader.setHyperspaceMode(false);
    }

    @Override
    public void afterDefinitionLoad(CombatEngineAPI engine) {
        super.afterDefinitionLoad(engine);
        engine.addPlugin(fight.referee());
    }
}
