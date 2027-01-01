package com.ghostcorearena.ui;

import java.awt.Color;
import java.util.List;
import java.util.function.Consumer;

import org.lwjgl.input.Keyboard;

import com.fs.starfarer.api.campaign.CustomUIPanelPlugin;
import com.fs.starfarer.api.input.InputEventAPI;
import com.fs.starfarer.api.ui.PositionAPI;

/** The root of a screen: an opaque background, because the game's visual dialog is see-through, and Escape. */
final class Backdrop implements CustomUIPanelPlugin {
    private static final Color BACKGROUND = new Color(4, 8, 11);

    private final Box box;
    private final Consumer<String> onButton;
    private final Runnable onEscape;

    Backdrop(Consumer<String> onButton, Runnable onEscape) {
        this.box = new Box(onButton).fill(BACKGROUND);
        this.onButton = onButton;
        this.onEscape = onEscape;
    }

    @Override public void positionChanged(PositionAPI position) { box.positionChanged(position); }
    @Override public void renderBelow(float alphaMult) { box.renderBelow(alphaMult); }
    @Override public void render(float alphaMult) {}
    @Override public void advance(float amount) {}
    @Override public void buttonPressed(Object id) { onButton.accept(String.valueOf(id)); }

    @Override
    public void processInput(List<InputEventAPI> events) {
        for (InputEventAPI e : events) {
            if (e.isConsumed() || !e.isKeyDownEvent() || e.getEventValue() != Keyboard.KEY_ESCAPE) continue;
            e.consume();
            onEscape.run();
        }
    }
}
