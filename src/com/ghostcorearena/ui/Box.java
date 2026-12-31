package com.ghostcorearena.ui;

import java.awt.Color;
import java.util.List;
import java.util.function.Consumer;

import org.lwjgl.opengl.GL11;

import com.fs.starfarer.api.campaign.CustomUIPanelPlugin;
import com.fs.starfarer.api.input.InputEventAPI;
import com.fs.starfarer.api.ui.PositionAPI;

/** A panel background: a fill, a coloured strip on the left, an outline, a bar or Star Level icons. */
final class Box implements CustomUIPanelPlugin {
    private static final float STRIP = 3f;
    private static final int STAR_POINTS = 5;

    private final Consumer<String> onButton;
    private PositionAPI position;
    private Color fill;
    private Color strip;
    private Color outline;
    private Color bar;
    private float barShare;
    private int stars;
    private float starsX;
    private float starsY;

    Box(Consumer<String> onButton) {
        this.onButton = onButton;
    }

    Box fill(Color c) {
        fill = c;
        return this;
    }

    Box strip(Color c) {
        strip = c;
        return this;
    }

    Box outline(Color c) {
        outline = c;
        return this;
    }

    Box bar(Color c, float share) {
        bar = c;
        barShare = Math.max(0f, Math.min(1f, share));
        return this;
    }

    /** Stars from this point, measured from the panel's top left. */
    Box stars(int count, float x, float y) {
        stars = count;
        starsX = x;
        starsY = y;
        return this;
    }

    @Override
    public void positionChanged(PositionAPI position) {
        this.position = position;
    }

    @Override
    public void renderBelow(float alphaMult) {
        if (position == null) return;
        float x = position.getX();
        float y = position.getY();
        float w = position.getWidth();
        float h = position.getHeight();
        GL11.glPushAttrib(GL11.GL_ENABLE_BIT | GL11.GL_COLOR_BUFFER_BIT | GL11.GL_CURRENT_BIT);
        GL11.glDisable(GL11.GL_TEXTURE_2D);
        GL11.glEnable(GL11.GL_BLEND);
        GL11.glBlendFunc(GL11.GL_SRC_ALPHA, GL11.GL_ONE_MINUS_SRC_ALPHA);
        if (fill != null) rect(fill, alphaMult, x, y, x + w, y + h);
        if (strip != null) rect(strip, alphaMult, x, y, x + STRIP, y + h);
        if (bar != null) rect(bar, alphaMult, x, y, x + w * barShare, y + h);
        if (outline != null) {
            rect(outline, alphaMult, x, y, x + w, y + 1f);
            rect(outline, alphaMult, x, y + h - 1f, x + w, y + h);
            rect(outline, alphaMult, x, y, x + 1f, y + h);
            rect(outline, alphaMult, x + w - 1f, y, x + w, y + h);
        }
        for (int i = 0; i < stars; i++) star(alphaMult, x + starsX + 7f + i * 15f, y + h - starsY - 7f);
        GL11.glPopAttrib();
    }

    private static void color(Color c, float alphaMult) {
        GL11.glColor4f(c.getRed() / 255f, c.getGreen() / 255f, c.getBlue() / 255f, c.getAlpha() / 255f * alphaMult);
    }

    private static void rect(Color c, float alphaMult, float x1, float y1, float x2, float y2) {
        color(c, alphaMult);
        GL11.glRectf(x1, y1, x2, y2);
    }

    private static void star(float alphaMult, float cx, float cy) {
        color(RunScreen.GOLD, alphaMult);
        GL11.glBegin(GL11.GL_TRIANGLE_FAN);
        GL11.glVertex2f(cx, cy);
        for (int i = 0; i <= STAR_POINTS * 2; i++) {
            double angle = Math.PI / 2 + i * Math.PI / STAR_POINTS;
            float r = i % 2 == 0 ? 7f : 3f;
            GL11.glVertex2f(cx + (float) Math.cos(angle) * r, cy + (float) Math.sin(angle) * r);
        }
        GL11.glEnd();
    }

    @Override
    public void buttonPressed(Object id) {
        onButton.accept(String.valueOf(id));
    }

    @Override public void render(float alphaMult) {}
    @Override public void advance(float amount) {}
    @Override public void processInput(List<InputEventAPI> events) {}
}
