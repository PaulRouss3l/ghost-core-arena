package com.ghostcorearena.combat;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.combat.BattleCreationContext;
import com.fs.starfarer.api.combat.EngagementResultAPI;
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.fleet.FleetGoal;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.fleet.FleetMemberType;
import com.fs.starfarer.api.impl.campaign.fleets.FleetFactoryV3;
import com.fs.starfarer.api.impl.campaign.ids.Factions;
import com.fs.starfarer.api.impl.campaign.ids.MemFlags;
import com.fs.starfarer.api.impl.campaign.ids.Personalities;
import com.fs.starfarer.api.loading.VariantSource;
import com.ghostcorearena.net.FightStats;
import com.ghostcorearena.rules.Officer;
import com.ghostcorearena.rules.RunShip;
import com.ghostcorearena.rules.ShipPool;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.GameHulls;
import com.ghostcorearena.run.Opponent;
import com.ghostcorearena.run.RunManager;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;

/** One fight of a Run: builds both fleets, starts the battle, says who won. Never saved. */
public final class ArenaFight {
    private final ArenaRun run;
    private final CampaignFleetAPI enemy;
    private final Map<FleetMemberAPI, FightStats.Ship> enemyShips = new LinkedHashMap<>();
    private FightReferee referee;

    public ArenaFight(ArenaRun run) {
        this.run = run;
        Opponent o = run.opponent;
        FactionAPI faction = Global.getSector().getFaction(o.factionId);
        // The opponent's mod may have been removed; it only changes the names and portraits.
        String factionId = faction == null ? Factions.INDEPENDENT : o.factionId;
        PersonAPI commander = Global.getSector().getFaction(factionId).createRandomPerson();
        enemy = build(factionId, o.name, o.ships, o.flagship, commander, false, GameHulls::variant,
                enemyShips);
        // Now, not at the start of the battle: the player sees this fleet first.
        makeReady(enemy);
    }

    public CampaignFleetAPI enemyFleet() {
        return enemy;
    }

    /** Swaps the fleets and starts the battle. {@link #finish} must follow, or {@link #cancel} if this throws. */
    public void engage(InteractionDialogAPI dialog) {
        PersonAPI player = Global.getSector().getPlayerPerson();
        List<RunShip> ships = RunManager.shop(run).active();
        ShipPool pool = RunManager.pool(run);
        Map<FleetMemberAPI, FightStats.Ship> ownShips = new LinkedHashMap<>();
        CampaignFleetAPI own = build(Factions.PLAYER, "Run Fleet", ships, run.shop.flagship, player, true,
                id -> pool.get(id).variantId, ownShips);
        for (String id : Global.getSector().getCharacterData().getAbilities()) own.addAbility(id);

        Officer lent = null;
        for (RunShip s : ships) if (s.uid == run.shop.flagship) lent = s.officer;
        PlayerSwap.begin(own, lent);
        own.getContainingLocation().addEntity(enemy);
        enemy.setLocation(own.getLocation().x, own.getLocation().y);
        makeReady(own);

        referee = new FightReferee(ownShips, enemyShips);
        enemy.getMemoryWithoutUpdate().set(GCAConstants.MEM_FIGHT, this);
        BattleCreationContext context = new BattleCreationContext(own, FleetGoal.ATTACK, enemy, FleetGoal.ATTACK);
        context.setPlayerCommandPoints((int) own.getCommanderStats().getCommandPoints().getModifiedValue());
        GCALog.info("Fight at Run Cycle " + run.shop.cycle + ": " + ships.size() + " ships against "
                + run.opponent.ships.size() + ", lowest readiness " + lowestReadiness(own) + "% against "
                + lowestReadiness(enemy) + "%");
        dialog.startBattle(context);
    }

    FightReferee referee() {
        return referee;
    }

    /** Gives the real fleet back and says how the fight ended. */
    public FightOutcome finish(EngagementResultAPI result) {
        cancel();
        boolean won = referee.playerWon(result.didPlayerWin());
        GCALog.info("Fight " + (won ? "won" : "lost") + ", " + referee.summary());
        return referee.outcome(won, run.opponent.name);
    }

    /** Gives the real fleet back. */
    public void cancel() {
        PlayerSwap.restore();
        if (enemy.getContainingLocation() != null) enemy.getContainingLocation().removeEntity(enemy);
    }

    /** What decided the fight, for the player. */
    public String summary() {
        return referee.summary();
    }

    /** @param records gets an empty record for each ship, in order */
    private static CampaignFleetAPI build(String factionId, String name, List<RunShip> ships, int flagship,
                                          PersonAPI commander, boolean playerSide,
                                          Function<String, String> variantOf,
                                          Map<FleetMemberAPI, FightStats.Ship> records) {
        CampaignFleetAPI fleet = FleetFactoryV3.createEmptyFleet(factionId, null, null);
        // It stores the null type, which other mods fail to read.
        fleet.getMemoryWithoutUpdate().unset(MemFlags.MEMORY_KEY_FLEET_TYPE);
        fleet.setName(name);
        fleet.setCommander(commander);
        FactionAPI faction = Global.getSector().getFaction(factionId);
        for (RunShip s : ships) {
            ShipVariantAPI variant = Global.getSettings().getVariant(variantOf.apply(s.hullId)).clone();
            variant.setSource(VariantSource.REFIT);
            if (s.stars > 1) variant.addPermaMod(StarHullMod.id(s.stars));
            FleetMemberAPI m = Global.getFactory().createFleetMember(FleetMemberType.SHIP, variant);
            fleet.getFleetData().addFleetMember(m);
            records.put(m, record(s, m));
            m.setShipName(fleet.getFleetData().pickShipName(m, null));
            boolean isFlagship = s.uid == flagship;
            if (isFlagship && (playerSide || s.officer == null)) {
                m.setCaptain(commander);
            } else if (s.officer != null) {
                PersonAPI officer = officer(faction, s.officer);
                if (playerSide) fleet.getFleetData().addOfficer(officer);
                m.setCaptain(officer);
            }
            if (isFlagship) fleet.getFleetData().setFlagship(m);
            // Without this, ships without an officer follow their faction's doctrine.
            m.setPersonalityOverride(s.officer == null ? Personalities.STEADY : s.officer.personality);
        }
        return fleet;
    }

    private static FightStats.Ship record(RunShip s, FleetMemberAPI m) {
        FightStats.Ship r = new FightStats.Ship();
        r.hullId = s.hullId;
        r.stars = s.stars;
        r.hitpoints = m.getHullSpec().getHitpoints();
        return r;
    }

    private static PersonAPI officer(FactionAPI faction, Officer o) {
        PersonAPI p = faction.createRandomPerson();
        p.setPersonality(o.personality);
        p.getStats().setSkipRefresh(true);
        p.getStats().setLevel(o.level);
        for (String id : knownSkills(o)) p.getStats().setSkillLevel(id, 1f);
        p.getStats().setSkipRefresh(false);
        p.getStats().refreshCharacterStatsEffects();
        return p;
    }

    /** The officer's skills, without those whose mod is gone. */
    static List<String> knownSkills(Officer o) {
        List<String> ids = new ArrayList<>(o.skills);
        ids.retainAll(Global.getSettings().getSkillIds());
        return ids;
    }

    private static int lowestReadiness(CampaignFleetAPI fleet) {
        float lowest = 1f;
        for (FleetMemberAPI m : fleet.getFleetData().getMembersListCopy()) {
            lowest = Math.min(lowest, m.getRepairTracker().getCR());
        }
        return Math.round(100f * lowest);
    }

    /** Full crew, hull and combat readiness. Crew comes first: a ship short of crew has a lower maximum. */
    private static void makeReady(CampaignFleetAPI fleet) {
        fleet.getFleetData().setSyncNeeded();
        fleet.getFleetData().syncIfNeeded();
        fleet.getCargo().addCrew((int) Math.ceil(fleet.getFleetData().getMinCrew()) + 10);
        fleet.getFleetData().setSyncNeeded();
        fleet.getFleetData().syncIfNeeded();
        for (FleetMemberAPI m : fleet.getFleetData().getMembersListCopy()) {
            m.updateStats();
            m.getStatus().repairFully();
            m.getRepairTracker().setCR(m.getRepairTracker().getMaxCR());
        }
    }
}
