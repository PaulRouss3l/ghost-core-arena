package com.ghostcorearena.ui;

import java.awt.Color;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.CustomUIPanelPlugin;
import com.fs.starfarer.api.campaign.CustomVisualDialogDelegate;
import com.fs.starfarer.api.ui.Alignment;
import com.fs.starfarer.api.ui.CustomPanelAPI;
import com.fs.starfarer.api.ui.TooltipMakerAPI;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.net.Messages.Ladder;
import com.ghostcorearena.net.Messages.LadderRow;
import com.ghostcorearena.net.Messages.Profile;

/** The best players, and where this one stands. */
public final class LadderScreen implements CustomVisualDialogDelegate {
    public static final float WIDTH = 620f;
    public static final float HEIGHT = 660f;
    private static final float HEADER = 64f;
    private static final float FOOTER = 40f;

    private final Ladder ladder;
    private final Runnable onClose;
    private final Backdrop backdrop = new Backdrop(id -> close(), this::close);
    private DialogCallbacks callbacks;

    public LadderScreen(Ladder ladder, Runnable onClose) {
        this.ladder = ladder;
        this.onClose = onClose;
    }

    private void close() {
        callbacks.dismissDialog();
    }

    @Override
    public void init(CustomPanelAPI panel, DialogCallbacks callbacks) {
        this.callbacks = callbacks;
        Color h = Misc.getHighlightColor();
        Profile me = ladder.me();

        TooltipMakerAPI top = panel.createUIElement(WIDTH - 20f, HEADER, false);
        top.addTitle("Ladder");
        if (me.rank() == 0) {
            top.addPara("%s, Rating %s. Your first Run against other players puts you on the Ladder.", 6f, h,
                    me.name(), "" + me.rating());
        } else {
            top.addPara("%s, Rating %s, rank %s.", 6f, h, me.name(), "" + me.rating(), "" + me.rank());
        }
        panel.addUIElement(top).inTL(10f, 6f);

        TooltipMakerAPI list = panel.createUIElement(WIDTH - 20f, HEIGHT - HEADER - FOOTER - 8f, true);
        list.beginTable(Global.getSector().getPlayerFaction(), 22f, "Rank", 70f, "Name", 300f, "Rating", 100f,
                "Runs", 100f);
        for (LadderRow r : ladder.top()) {
            Color c = r.rank() == me.rank() ? h : Misc.getTextColor();
            list.addRow(Alignment.MID, c, "" + r.rank(), Alignment.LMID, c, r.name(), Alignment.MID, c, "" + r.rating(),
                    Alignment.MID, c, "" + r.ratedRuns());
        }
        list.addTable("Nobody yet: be the first.", 0, 4f);
        panel.addUIElement(list).inTL(10f, HEADER);

        TooltipMakerAPI bottom = panel.createUIElement(160f, FOOTER, false);
        bottom.addButton("Back", "close", 140f, 26f, 2f);
        panel.addUIElement(bottom).inTL(WIDTH - 160f, HEIGHT - FOOTER);
    }

    @Override public CustomUIPanelPlugin getCustomPanelPlugin() { return backdrop; }
    @Override public float getNoiseAlpha() { return 0f; }
    @Override public void advance(float amount) {}
    @Override public void reportDismissed(int option) { onClose.run(); }
}
