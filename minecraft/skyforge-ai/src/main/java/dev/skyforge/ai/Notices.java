package dev.skyforge.ai;

import dev.skyforge.ai.space.Climate;
import dev.skyforge.ai.space.Stars;
import dev.skyforge.client.Wren;
import dev.skyforge.compat.Space;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.monster.Creeper;
import net.minecraft.world.item.ItemStack;

/** Small things worth pointing out, each in several ways so it doesn't sound like a recording. */
final class Notices {
   private static final Map<String, Integer> LAST = new HashMap<>(), SAID = new HashMap<>();
   private static final Map<String, Boolean> WAS = new HashMap<>();
   private static int clock;
   private static String world = "";

   private Notices() {
   }

   /** Speaks when something starts being true, and again only after {@code gap} seconds. */
   private static void when(boolean now, String key, int gap, String... ways) {
      boolean before = Boolean.TRUE.equals(WAS.put(key, now));
      if (!now || before || clock - LAST.getOrDefault(key, -99999) < gap) {
         return;
      }
      LAST.put(key, clock);
      int n = SAID.merge(key, 1, Integer::sum) - 1;
      say(ways[(n + key.hashCode() % ways.length + ways.length) % ways.length]);
   }

   private static void say(String text) {
      LocalPlayer p = net.minecraft.client.Minecraft.getInstance().player;
      if (p != null && SuitHelper.active(p) != null && SuitHelper.powered(p) && SuitHelper.worn(p, EquipmentSlot.HEAD) != null) {
         Wren.say(text);                            // shown in the helmet, and passed on to the assistant from there
      } else {
         Link.send("alert", text);
      }
   }

   static void tick(LocalPlayer p) {
      if (p.tickCount % 20 != 0) {
         return;
      }
      clock++;
      if (SuitHelper.active(p) == null && !Link.up() || p.isSpectator()) {
         return;
      }
      String here = p.level().dimension().location().toString();
      if (!here.equals(world)) {
         boolean first = world.isEmpty();
         world = here;
         WAS.clear();
         if (!first && Stars.here() && !Space.isOrbit(p.level()) && !Stars.world(p.level()).isEmpty() && !here.equals("minecraft:overworld")) {
            float[] f = Stars.facts(Stars.world(p.level()));
            if (f != null) {
               say(Climate.words(f[2]) + " outside, " + Math.round(f[0] * 100) + "% gravity" + (f[1] > 0 ? ", and the air is good." : ". No air, so keep the suit sealed."));
            }
         }
      }
      long day = p.level().getDayTime() % 24000;
      boolean earth = here.equals("minecraft:overworld"), creative = p.getAbilities().instabuild, suited = SuitHelper.active(p) != null;
      if (earth) {
         when(day > 12200 && day < 13500, "dusk", 300, "The sun is going down. Mobs will be out soon.", "About a minute of daylight left. Bed, or a fight?", "Night is coming. I'll keep my eyes open.",
            "It's getting dark. Do we have torches?");
         when(day < 1200, "dawn", 300, "Morning. We made it through the night.", "Sun's up. The burning ones will sort themselves out.", "Good morning. What are we building today?");
         when(p.level().isThundering(), "storm", 600, "Thunder overhead. Don't stand by tall trees.", "There's a storm on us. Creepers and lightning mix badly.", "Lightning about. Flying high is a bad idea right now.");
      }
      if (!creative) {
         int food = p.getFoodData().getFoodLevel();
         when(food <= 8, "food", 240, "You haven't eaten in a while.", "Time for a snack. You stop healing when you're this hungry.", "Your stomach is louder than the thrusters.", "Eat something before the next fight.");
         when(p.getInventory().getFreeSlot() < 0, "bags", 420, "Your bags are full. Maybe drop some things at home.", "There's no room left for anything we find.", "We're carrying all we can.");
         ItemStack hand = p.getMainHandItem();
         when(hand.isDamageableItem() && hand.getMaxDamage() - hand.getDamageValue() < Math.max(8, hand.getMaxDamage() / 14), "tool", 90,
            "That " + hand.getHoverName().getString() + " is about to break.", "Go easy, your " + hand.getHoverName().getString() + " has a few uses left.");
         when(p.getAirSupply() < 90 && p.isUnderWater(), "air", 40, "You're running out of breath. Up, now.", "Air is nearly gone. Surface.");
         when(p.experienceLevel >= 30, "levels", 900, "Thirty levels saved up. That's a top enchantment.", "You have enough levels to enchant something good.");
      }
      when(p.level().getEntitiesOfClass(Creeper.class, p.getBoundingBox().inflate(7), c -> c.isAlive() && behind(p, c)).size() > 0, "creeper", 25,
         "Creeper behind you!", "Behind you. Creeper.", "Turn round, there's a creeper!");
      int toxin = dev.skyforge.ai.gear.Body.toxin;
      when(toxin >= 25, "toxin1", 120, "That core is leaking into your blood. A quarter of the way to trouble.", "Core toxin is building up. A Star or Prism core runs clean.");
      when(toxin >= 50, "toxin2", 120, "Core sickness is setting in. Take the suit off for a while, or drink a Core Flush.", "Half way to poisoned. I'd swap that core soon.");
      when(toxin >= 75, "toxin3", 90, "Your blood is three quarters core toxin. Flush it out, now.", "This core is making you really ill. Suit off, please.");
      when(toxin >= 100, "toxin4", 60, "Toxin is at its worst. Core Flush, or get out of the suit!");
      if (suited) {
         float t = Climate.outside(p);
         when(t < Climate.COLD, "cold", 180, "It's " + Climate.words(t) + " out there. Ice is forming on the plates.", Climate.words(t) + ". I'm running the heaters.", "Freezing out here, " + Climate.words(t) + ". Watch the thrusters.");
         when(t > Climate.HOT && t < 1000, "heat", 180, Climate.words(t) + " outside. The core will run warm.", "It's an oven out there, " + Climate.words(t) + ". Go easy on boost.", "Plating is heating up, " + Climate.words(t) + " outside.");
         when(p.isInLava(), "lava", 30, "We're standing in lava! Up!", "Lava. The suit won't last long in this.");
      }
      if (clock > 0 && clock % 2700 == 0) {
         say(new String[]{"We've been at it for a good while. Stretch your legs?", "Quick reminder to drink some water.", "Long session. Your eyes could use a minute off the screen."}[clock / 2700 % 3]);
      }
   }

   private static boolean behind(LocalPlayer p, Creeper c) {
      var to = c.position().subtract(p.position()).normalize();
      return to.dot(p.getViewVector(1)) < 0.1 && p.hasLineOfSight(c);
   }
}
