package com.ghostcorearena.station;

import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

import org.lwjgl.input.Keyboard;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.combat.EngagementResultAPI;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.combat.ArenaFight;
import com.ghostcorearena.combat.FightOutcome;
import com.ghostcorearena.net.ApiError;
import com.ghostcorearena.net.Messages.FightStatus;
import com.ghostcorearena.net.Report;
import com.ghostcorearena.online.Online;
import com.ghostcorearena.reward.Rewards;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.GameHulls;
import com.ghostcorearena.run.Opponent;
import com.ghostcorearena.run.RunManager;
import com.ghostcorearena.ui.GameNames;
import com.ghostcorearena.ui.LadderScreen;
import com.ghostcorearena.ui.NameDialog;
import com.ghostcorearena.ui.ResultScreen;
import com.ghostcorearena.ui.RunScreen;
import com.ghostcorearena.util.GCALog;

/** The station's dialog: play online or not, start a Run, resume it, fight, abandon it. */
public final class ArenaDialog implements InteractionDialogPlugin {
    private static final int FACTIONS_PER_PAGE = 7;
    /** Most answers come sooner, and a double click must not pick the option that replaces the clicked one. */
    private static final float SECONDS_BEFORE_SKIP = 2f;

    private enum Opt {
        JOIN, STAY_OFFLINE, BEGIN, NEXT_PAGE, BACK, SHOP, FIND_OPPONENT, FACE_BOT, ENGAGE, REPORT_NAME, ENDLESS, FINISH,
        ABANDON, ABANDON_CONFIRM, LADDER, PROFILE, RENAME, DELETE, DELETE_CONFIRM, STOP_WAITING, LEAVE
    }

    private final Online online = Online.get();
    private InteractionDialogAPI dialog;
    private TextPanelAPI text;
    private OptionPanelAPI options;
    private List<FactionAPI> factions;
    private int page;
    private ArenaFight fight;
    /** To show on the next frame, once the game is back from the battle. */
    private ResultScreen result;
    /** What "Do not wait" does, while the server is asked something. */
    private Runnable onStopWaiting;
    /** Its label until it is shown, then null. */
    private String skipLabel;
    private float waited;
    /** Grows with each question; an answer to an older one comes too late and is ignored. */
    private int question;
    /** The question that {@link #skipLabel} belongs to. */
    private int askedLast;

    @Override
    public void init(InteractionDialogAPI dialog) {
        this.dialog = dialog;
        this.text = dialog.getTextPanel();
        this.options = dialog.getOptionPanel();
        online.setDialog((message, color) -> text.addPara(message, color));
        text.addPara("Rows of dormant consoles light up as you dock. Somewhere below, a Ghost Core replays old battles, "
                + "ship by ship, waiting for someone to fight them.");
        ArenaRun run = RunManager.get();
        if (run != null && !RunManager.repair(run)) {
            text.addPara("The ships of your Run no longer exist in this Sector. The Run is closed.",
                    Misc.getNegativeHighlightColor());
            reportEnd(run);
            Rewards.payRun(run, text);
        }
        if (online.isOn()) collectEarnings();
        showMain();
    }

    private void collectEarnings() {
        online.earnings(e -> {
            // Too late if the player has left: the next visit pays.
            if (dialog != null) Rewards.payGhostEarnings(e, text);
        });
    }

    private void leave() {
        online.setDialog(null);
        question++;
        result = null;
        dialog.dismiss();
        dialog = null;
    }

    private void showMain() {
        options.clearOptions();
        ArenaRun run = RunManager.get();
        if (!online.isDecided()) {
            showConsent();
            return;
        }
        if (run == null) {
            text.addPara("Your fleet stays docked and untouched during a Run. With three wins or more, every win pays credits. "
                    + "The tenth also earns a Ghost Core.");
            options.addOption("Begin a Run", Opt.BEGIN);
        } else if (RunManager.isWon(run)) {
            text.addPara("Ten victories: the Run is won. You can end it here, or go on in Endless until your third loss.",
                    Misc.getPositiveHighlightColor());
            options.addOption("End the Run", Opt.FINISH);
            options.addOption("Go on in Endless", Opt.ENDLESS);
        } else if (run.opponent != null) {
            showOpponent(run);
        } else {
            text.addPara("Run Cycle %s. Wins: %s. Losses: %s. %s", Misc.getHighlightColor(), "" + run.shop.cycle,
                    "" + run.wins, "" + run.losses, status(run) + ".");
            options.addOption("Enter the Shop", Opt.SHOP);
            options.addOption("Abandon the Run", Opt.ABANDON);
        }
        if (online.isOn()) {
            options.addOption("See the Ladder", Opt.LADDER);
            options.addOption("Your online profile", Opt.PROFILE);
        } else {
            options.addOption("Play online", Opt.PROFILE);
        }
        addLast("Leave", Opt.LEAVE);
    }

    /** The option that Escape picks. */
    private void addLast(String label, Opt option) {
        options.addOption(label, option);
        options.setShortcut(option, Keyboard.KEY_ESCAPE, false, false, false, true);
    }

    private String status(ArenaRun run) {
        if (!online.covers(run)) return "Bots only, unrated";
        if (run.endless) return "Online, Endless";
        return run.rated ? "Online, rated" : "Online, unrated";
    }

    // Online profile

    private void showConsent() {
        options.clearOptions();
        text.addPara("The Ghost Core can also fly the fleets of other players.", Misc.getHighlightColor());
        text.addPara("Online, you meet fleets that other players left behind, and they meet yours. Your results give "
                + "you a Rating and a place on the Ladder, and your Ghost Fleets earn you credits while you are away.");
        text.addPara("For this, the game sends to arena.paulroussel.fr: the name you choose, which other players see; "
                + "the factions, ships and officers of your Runs, and how your fights went: who won, how long "
                + "it took, and the damage each ship dealt and took; the list of ships in your game, mods included, and a "
                + "code computed from your mod list, so that you only meet players who have the same mods. Nothing else from your campaign or your computer is sent, and your internet "
                + "address is not kept.");
        text.addPara("Fleets are deleted after 90 days, and players after 6 months without a visit. You can delete "
                + "everything here at any time; backups keep a copy for up to 14 days. Totals that name nobody, like how "
                + "often each ship wins and the damage it deals, are kept to balance the game.");
        text.addPara("If you refuse, nothing is sent, and your Runs are against Bot Fleets only, with the same rewards.");
        options.addOption("Play online", Opt.JOIN);
        options.addOption("Play against bots only", Opt.STAY_OFFLINE);
        addLast("Leave", Opt.LEAVE);
    }

    private void showProfile() {
        options.clearOptions();
        text.addPara("You play online as %s.", Misc.getHighlightColor(), online.playerName());
        options.addOption("Change your name", Opt.RENAME);
        options.addOption("Delete your online data", Opt.DELETE);
        addLast("Back", Opt.BACK);
    }

    /** The server's answer may come after "Do not wait": the consent question is settled then. */
    private boolean joinedMeanwhile() {
        if (!online.isOn()) return false;
        text.addPara("You are already in the Arena, as %s. Your online profile lets you delete your data.",
                Misc.getHighlightColor(), online.playerName());
        showMain();
        return true;
    }

    private void join(String name) {
        if (joinedMeanwhile()) return;
        ask("Do not wait", this::showConsent);
        online.join(name, now(() -> {
            text.addPara("Welcome to the Arena, %s.", Misc.getHighlightColor(), online.playerName());
            if (RunManager.get() != null) {
                text.addPara("The Run in progress stays against bots only. Your next one will be online.",
                        Misc.getGrayColor());
            }
            showMain();
        }), now(e -> {
            explain(e);
            showConsent();
        }));
    }

    private void rename(String name) {
        ask("Do not wait", this::showProfile);
        online.rename(name, now(this::showProfile), now(e -> {
            explain(e);
            if (online.isOn()) showProfile();
            else showMain();
        }));
    }

    private void deletePlayer() {
        ask("Do not wait", this::showProfile);
        online.deletePlayer(now(() -> {
            text.addPara("Your online data is deleted. You now play against bots only.");
            showMain();
        }), now(e -> {
            explain(e);
            showMain();
        }));
    }

    private void showLadder() {
        ask("Do not wait", this::showMain);
        online.ladder(now(l -> {
            options.clearOptions();
            dialog.showCustomVisualDialog(LadderScreen.WIDTH, LadderScreen.HEIGHT,
                    new LadderScreen(l, this::showMain));
        }), now(e -> {
            explain(e);
            showMain();
        }));
    }

    // Waiting for the server

    /** Shows that the server is being asked. Wrap what reads the answer in {@link #now}. */
    private void ask(String skipLabel, Runnable onSkip) {
        question++;
        onStopWaiting = onSkip;
        text.addPara("Contacting the Arena server...", Misc.getGrayColor());
        options.clearOptions();
        this.skipLabel = skipLabel;
        waited = 0f;
        askedLast = question;
    }

    private void offerToSkip(float amount) {
        if (skipLabel == null || askedLast != question) return;
        waited += amount;
        if (waited < SECONDS_BEFORE_SKIP) return;
        options.addOption(skipLabel, Opt.STOP_WAITING);
        skipLabel = null;
    }

    private <T> Consumer<T> now(Consumer<T> then) {
        int asked = question;
        return answer -> {
            if (asked != question) return;
            question++;
            then.accept(answer);
        };
    }

    private Runnable now(Runnable then) {
        Consumer<Void> c = now(nothing -> then.run());
        return () -> c.accept(null);
    }

    private void explain(ApiError e) {
        text.addPara("%s", Misc.getNegativeHighlightColor(), Online.explain(e));
    }

    // Starting a Run

    private void showFactions() {
        options.clearOptions();
        factions = RunManager.startingFactions();
        if (factions.isEmpty()) {
            text.addPara("No faction of this Sector has a ship to lend.", Misc.getNegativeHighlightColor());
        }
        if (page * FACTIONS_PER_PAGE >= factions.size()) page = 0;
        int from = page * FACTIONS_PER_PAGE;
        int to = Math.min(factions.size(), from + FACTIONS_PER_PAGE);
        for (FactionAPI f : factions.subList(from, to)) {
            options.addOption(Misc.ucFirst(f.getDisplayName()), f, f.getBaseUIColor(), null);
        }
        if (factions.size() > FACTIONS_PER_PAGE) options.addOption("More factions", Opt.NEXT_PAGE);
        addLast("Back", Opt.BACK);
    }

    private void begin(FactionAPI faction) {
        if (!online.isOn()) {
            begin(faction, RunManager.draw(faction));
            return;
        }
        ask("Play this Run against bots only", () -> begin(faction, RunManager.draw(faction)));
        online.prepareRun(faction, now(run -> begin(faction, run)), now(e -> {
            explain(e);
            if (!online.isOn()) {
                showMain();
                return;
            }
            text.addPara("You can try again, or play this Run against bots only: same rewards, but it does not count "
                    + "for your Rating.");
            options.clearOptions();
            options.addOption("Try again", faction);
            options.addOption("Play this Run against bots only", Opt.FACE_BOT);
            addLast("Back", Opt.BACK);
            onFaceBot = () -> begin(faction, RunManager.draw(faction));
        }));
    }

    /** What the Bot Fleet option does: it comes up when a Run starts, and before a fight. */
    private Runnable onFaceBot;

    /** @param run null when new numbers of the server left the faction without a ship to lend */
    private void begin(FactionAPI faction, ArenaRun run) {
        if (run == null) {
            showFactions();
            return;
        }
        RunManager.begin(run);
        text.addPara("%s lends you one ship: %s.", Misc.getHighlightColor(),
                Misc.ucFirst(faction.getDisplayNameWithArticle()), GameNames.hull(run.startingHullId));
        openShop();
    }

    private void openShop() {
        options.clearOptions();
        ArenaRun run = RunManager.get();
        RunScreen screen = new RunScreen(run, GameHulls.officerSkills(), status(run), this::showMain,
                this::findOpponent);
        dialog.showCustomVisualDialog(RunScreen.WIDTH, RunScreen.HEIGHT, screen);
    }

    // Opponent

    private void findOpponent() {
        ArenaRun run = RunManager.get();
        if (!online.covers(run)) {
            faceBot(run, false);
            return;
        }
        ask("Fight a Bot Fleet instead", () -> faceBot(run, false));
        online.sendFleet(run, now(s -> opponentFound(run, s)), now(e -> {
            explain(e);
            if (!online.covers(run)) {
                text.addPara("This Run goes on against bots only, and no longer counts for your Rating.");
                faceBot(run, false);
                return;
            }
            text.addPara("You can try again, or fight a Bot Fleet this time: it does not count for your Rating, "
                    + "but the Run goes on.");
            options.clearOptions();
            options.addOption("Try again", Opt.FIND_OPPONENT);
            options.addOption("Fight a Bot Fleet", Opt.FACE_BOT);
            addLast("Back", Opt.BACK);
            onFaceBot = () -> faceBot(run, false);
        }));
    }

    private void opponentFound(ArenaRun run, FightStatus s) {
        if (!s.problems().isEmpty()) {
            text.addPara("The Arena server refused this fleet. The Run goes on, but it no longer counts for your "
                    + "Rating. If you did not change the game's files, please report it.",
                    Misc.getNegativeHighlightColor());
        }
        if (s.won() != null) {
            alreadyDecided(run, s.won());
        } else if (s.ghost() != null && RunManager.faceGhost(run, s.ghost())) {
            showMain();
        } else {
            text.addPara("No Ghost Fleet fits yours yet, so a Bot Fleet takes its place. This fight does not count "
                    + "for your Rating.", Misc.getGrayColor());
            faceBot(run, true);
        }
    }

    private void faceBot(ArenaRun run, boolean registered) {
        RunManager.faceBot(run, registered);
        showMain();
    }

    /** After going back to an older save, or when a fight was interrupted too often. */
    private void alreadyDecided(ArenaRun run, boolean won) {
        text.addPara("The Arena already has the result of this fight, and the first one is final: %s.",
                won ? Misc.getPositiveHighlightColor() : Misc.getNegativeHighlightColor(), won ? "victory" : "defeat");
        count(run, won);
    }

    /** The fleet is locked: the player sees the opponent but cannot adapt to it. */
    private void showOpponent(ArenaRun run) {
        Opponent o = run.opponent;
        fight = new ArenaFight(run);
        dialog.getVisualPanel().showFleetInfo(o.name, fight.enemyFleet(), null, null);
        if (o.ghost) {
            text.addPara("Your opponent for Run Cycle %s: the Ghost Fleet of %s, Rating %s, with %s ships. Your fleet "
                    + "is locked.", Misc.getHighlightColor(), "" + run.shop.cycle, o.name, "" + o.rating,
                    "" + o.ships.size());
        } else {
            text.addPara("Your opponent for Run Cycle %s: a Bot Fleet of %s ships. Your fleet is locked.",
                    Misc.getHighlightColor(), "" + run.shop.cycle, "" + o.ships.size());
        }
        text.addPara("Everything deploys and nobody retreats. After 10 minutes, the side with the larger share of its "
                + "fleet left wins. Your own skills do not count, but the officer of your flagship lends you theirs."
                + (o.registered ? " An interrupted fight can be started again once, then it counts as a loss." : ""),
                Misc.getGrayColor());
        options.addOption("Engage", Opt.ENGAGE);
        if (o.ghost && !o.reported && online.covers(run)) options.addOption("Report this name", Opt.REPORT_NAME);
        options.addOption("Abandon the Run", Opt.ABANDON);
    }

    private void reportName(ArenaRun run) {
        ask("Do not wait", this::showMain);
        online.reportName(run, now(() -> {
            run.opponent.reported = true;
            text.addPara("Thank you. The name will be looked at.");
            showMain();
        }), now(e -> {
            explain(e);
            showMain();
        }));
    }

    // Fight

    private void engage(ArenaRun run) {
        if (!run.opponent.registered || !online.covers(run)) {
            startBattle();
            return;
        }
        ask("Engage without waiting", this::startBattle);
        online.startFight(run, now(s -> {
            if (s.won() != null) alreadyDecided(run, s.won());
            else startBattle();
        }), now(e -> {
            explain(e);
            text.addPara(online.covers(run) ? "You fight anyway. The result will be sent later."
                    : "You fight anyway, but this Run no longer counts for your Rating.");
            startBattle();
        }));
    }

    private void startBattle() {
        options.clearOptions();
        dialog.getVisualPanel().fadeVisualOut();
        try {
            fight.engage(dialog);
        } catch (RuntimeException e) {
            GCALog.error("The fight could not start", e);
            fight.cancel();
            text.addPara("The fight could not start. Your fleet is back, and the Run did not change.",
                    Misc.getNegativeHighlightColor());
            showMain();
        }
    }

    @Override
    public void backFromEngagement(EngagementResultAPI battle) {
        if (fight == null) return;
        FightOutcome outcome = fight.finish(battle);
        boolean won = outcome.won;
        text.addPara((won ? "Victory" : "Defeat") + ": " + fight.summary() + ".",
                won ? Misc.getPositiveHighlightColor() : Misc.getNegativeHighlightColor());
        ArenaRun run = RunManager.get();
        if (online.covers(run)) {
            online.send(Report.fight(run.serverId, run.shop.cycle, won, !run.opponent.ghost, outcome.stats));
        }
        int cycle = run.shop.cycle;
        count(run, won);
        result = new ResultScreen(outcome, run, cycle);
    }

    /** Counts a decided fight, pays what it earns and goes on. */
    private void count(ArenaRun run, boolean won) {
        fight = null;
        if (won && run.wins + 1 == RunManager.WINS) Rewards.giveGhostCore(text);
        if (!RunManager.fightOver(run, won)) {
            text.addPara("Third loss: the Run is over, with %s wins.", Misc.getHighlightColor(), "" + run.wins);
            Rewards.payRun(run, text);
        }
        showMain();
    }

    // End of a Run

    private void closeRun(String message) {
        ArenaRun run = RunManager.get();
        RunManager.end();
        text.addPara(message);
        reportEnd(run);
        Rewards.payRun(run, text);
        showMain();
    }

    private void reportEnd(ArenaRun run) {
        if (online.covers(run)) online.send(Report.end(run.serverId));
    }

    private void confirm(String question, String label, Opt option) {
        text.addPara(question);
        options.clearOptions();
        options.addOption(label, option);
        addLast("Back", Opt.BACK);
    }

    @Override
    public void optionSelected(String optionText, Object data) {
        if (data instanceof FactionAPI) {
            dialog.addOptionSelectedText(data);
            begin((FactionAPI) data);
            return;
        }
        if (!(data instanceof Opt)) return;
        ArenaRun run = RunManager.get();
        switch ((Opt) data) {
            case JOIN:
                if (joinedMeanwhile()) break;
                NameDialog.show(dialog, Global.getSector().getPlayerPerson().getNameString(), this::join,
                        this::showConsent);
                break;
            case STAY_OFFLINE:
                if (joinedMeanwhile()) break;
                online.chooseOffline();
                text.addPara("Nothing will be sent. You can change your mind here at any time.");
                showMain();
                break;
            case PROFILE:
                if (online.isOn()) showProfile();
                else showConsent();
                break;
            case RENAME:
                NameDialog.show(dialog, online.playerName(), this::rename, this::showProfile);
                break;
            case DELETE:
                confirm("Delete your name, Rating, Ghost Fleets and earnings from the Arena server? This cannot be "
                        + "undone. A Run in progress goes on against bots only.", "Delete everything",
                        Opt.DELETE_CONFIRM);
                break;
            case DELETE_CONFIRM:
                deletePlayer();
                break;
            case LADDER:
                showLadder();
                break;
            case STOP_WAITING:
                question++;
                onStopWaiting.run();
                break;
            case BEGIN:
                text.addPara("Which faction do you fly for? It lends you your first ship. The Shop of this Run sells "
                        + "a few of its ships, and a random selection from everyone else.");
                page = 0;
                showFactions();
                break;
            case NEXT_PAGE:
                page++;
                showFactions();
                break;
            case SHOP:
                openShop();
                break;
            case FIND_OPPONENT:
                findOpponent();
                break;
            case FACE_BOT:
                onFaceBot.run();
                break;
            case ENGAGE:
                engage(run);
                break;
            case REPORT_NAME:
                reportName(run);
                break;
            case ENDLESS:
                run.endless = true;
                showMain();
                break;
            case FINISH:
                closeRun("The consoles salute you. The Run is over.");
                break;
            case ABANDON:
                confirm("Abandon this Run? Its ships are lost." + (online.covers(run) && run.rated && !run.endless
                        ? " For your Rating, it counts as one more loss." : ""), "Abandon", Opt.ABANDON_CONFIRM);
                break;
            case ABANDON_CONFIRM:
                closeRun("The consoles go dark. The Run is over.");
                break;
            case BACK:
                showMain();
                break;
            case LEAVE:
                leave();
                break;
        }
    }

    @Override
    public void advance(float amount) {
        online.readAnswers();
        offerToSkip(amount);
        if (result == null || dialog == null) return;
        ResultScreen screen = result;
        result = null;
        dialog.showCustomVisualDialog(ResultScreen.WIDTH, ResultScreen.HEIGHT, screen);
    }

    @Override public void optionMousedOver(String optionText, Object optionData) {}
    @Override public Object getContext() { return null; }
    @Override public Map<String, MemoryAPI> getMemoryMap() { return null; }
}
