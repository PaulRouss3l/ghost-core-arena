package com.ghostcorearena.station;

import com.fs.starfarer.api.PluginPick;
import com.fs.starfarer.api.campaign.BaseCampaignPlugin;
import com.fs.starfarer.api.campaign.AICoreOfficerPlugin;
import com.fs.starfarer.api.campaign.BattleCreationPlugin;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.ghostcorearena.combat.ArenaBattle;
import com.ghostcorearena.combat.ArenaFight;
import com.ghostcorearena.reward.GhostCoreOfficer;
import com.ghostcorearena.util.GCAConstants;

/** Opens our dialog at the station. Transient: registered again on every load. */
public final class ArenaCampaignPlugin extends BaseCampaignPlugin {

    @Override
    public String getId() {
        return GCAConstants.CAMPAIGN_PLUGIN;
    }

    @Override
    public boolean isTransient() {
        return true;
    }

    @Override
    public PluginPick<AICoreOfficerPlugin> pickAICoreOfficerPlugin(String commodityId) {
        if (!GCAConstants.GHOST_CORE.equals(commodityId)) return null;
        return new PluginPick<>(new GhostCoreOfficer(), PickPriority.MOD_SPECIFIC);
    }

    @Override
    public PluginPick<BattleCreationPlugin> pickBattleCreationPlugin(SectorEntityToken opponent) {
        if (opponent == null) return null;
        Object fight = opponent.getMemoryWithoutUpdate().get(GCAConstants.MEM_FIGHT);
        if (!(fight instanceof ArenaFight)) return null;
        return new PluginPick<>(new ArenaBattle((ArenaFight) fight), PickPriority.MOD_SPECIFIC);
    }

    @Override
    public PluginPick<InteractionDialogPlugin> pickInteractionDialogPlugin(SectorEntityToken target) {
        if (target == null) return null;
        InteractionDialogPlugin dialog = null;
        if (target.hasTag(GCAConstants.ARENA)) {
            dialog = new ArenaDialog();
        } else if (target.hasTag(SlayTheSector.STATION) && SlayTheSector.sharesStation()) {
            dialog = new StationMenu();
        }
        return dialog == null ? null : new PluginPick<>(dialog, PickPriority.MOD_SPECIFIC);
    }
}
