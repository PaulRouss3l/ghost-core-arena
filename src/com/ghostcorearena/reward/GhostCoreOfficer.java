package com.ghostcorearena.reward;

import java.util.Random;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.FullName.Gender;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.BaseAICoreOfficerPluginImpl;
import com.fs.starfarer.api.impl.campaign.ids.Personalities;
import com.fs.starfarer.api.impl.campaign.ids.Ranks;
import com.fs.starfarer.api.impl.campaign.ids.Skills;

/** The captain a Ghost Core makes on an automated ship: between a Beta and an Alpha core. */
public final class GhostCoreOfficer extends BaseAICoreOfficerPluginImpl {
    /** Weight in the Automated Ships skill: 3 for a Beta core, 4 for an Alpha. */
    private static final float AUTOMATED_MULT = 3.5f;
    private static final float ELITE = 2f;
    private static final String[] SKILLS = {Skills.HELMSMANSHIP, Skills.TARGET_ANALYSIS, Skills.IMPACT_MITIGATION,
            Skills.GUNNERY_IMPLANTS, Skills.COMBAT_ENDURANCE, Skills.FIELD_MODULATION};

    @Override
    public PersonAPI createPerson(String aiCoreId, String factionId, Random random) {
        PersonAPI p = Global.getFactory().createPerson();
        p.setFaction(factionId);
        p.setAICoreId(aiCoreId);
        p.setName(new FullName(Global.getSettings().getCommoditySpec(aiCoreId).getName(), "", Gender.ANY));
        p.setPortraitSprite("graphics/portraits/portrait_ai3b.png");
        p.getStats().setSkipRefresh(true);
        p.getStats().setLevel(SKILLS.length);
        for (String id : SKILLS) p.getStats().setSkillLevel(id, ELITE);
        p.getStats().setSkipRefresh(false);
        p.getMemoryWithoutUpdate().set(AUTOMATED_POINTS_MULT, AUTOMATED_MULT);
        p.setPersonality(Personalities.RECKLESS);
        p.setRankId(Ranks.SPACE_CAPTAIN);
        p.setPostId(null);
        return p;
    }
}
