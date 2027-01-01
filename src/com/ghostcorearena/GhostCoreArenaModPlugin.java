package com.ghostcorearena;

import com.fs.starfarer.api.BaseModPlugin;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.ghostcorearena.combat.SwapGuard;
import com.ghostcorearena.rules.Offer;
import com.ghostcorearena.net.FightStats;
import com.ghostcorearena.net.Report;
import com.ghostcorearena.online.Online;
import com.ghostcorearena.rules.Officer;
import com.ghostcorearena.rules.PoolShip;
import com.ghostcorearena.rules.Rarity;
import com.ghostcorearena.rules.RunShip;
import com.ghostcorearena.rules.ShopRules;
import com.ghostcorearena.rules.ShopState;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.Opponent;
import com.ghostcorearena.station.ArenaCampaignPlugin;
import com.ghostcorearena.station.ArenaIntel;
import com.ghostcorearena.station.ArenaStation;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;
import com.thoughtworks.xstream.XStream;

/**
 * Entry point for the Ghost Core Arena mod.
 * Registered via "modPlugin" in mod_info.json.
 */
public class GhostCoreArenaModPlugin extends BaseModPlugin {

    @Override
    public void onApplicationLoad() throws Exception {
        GCALog.info("Hello world: application loaded");
    }

    /** Short, stable save names. These classes and their fields must never be renamed after release. */
    @Override
    public void configureXStream(XStream x) {
        x.alias("GCA_Run", ArenaRun.class);
        x.alias("GCA_Opponent", Opponent.class);
        x.alias("GCA_ShopRules", ShopRules.class);
        x.alias("GCA_ShopState", ShopState.class);
        x.alias("GCA_RunShip", RunShip.class);
        x.alias("GCA_Officer", Officer.class);
        x.alias("GCA_Offer", Offer.class);
        x.alias("GCA_PoolShip", PoolShip.class);
        x.alias("GCA_Rarity", Rarity.class);
        x.alias("GCA_Report", Report.class);
        x.alias("GCA_FightStats", FightStats.class);
        x.alias("GCA_FightShip", FightStats.Ship.class);
        x.alias("GCA_FightDamage", FightStats.Damage.class);
        // Only in saves of the first test versions.
        x.omitField(ArenaRun.class, "pool");
        x.alias("GCA_ArenaIntel", ArenaIntel.class);
    }

    @Override
    public void onGameLoad(boolean newGame) {
        GCALog.info("Hello world: game loaded (newGame=" + newGame + ")");
        if (ModRemoval.isAsked()) {
            ModRemoval.run();
            return;
        }
        SectorAPI sector = Global.getSector();
        sector.unregisterPlugin(GCAConstants.CAMPAIGN_PLUGIN);
        sector.registerPlugin(new ArenaCampaignPlugin());
        sector.addTransientScript(new SwapGuard());
        Online.start();
        ArenaStation.ensure();
        ArenaIntel.ensure();
    }
}
