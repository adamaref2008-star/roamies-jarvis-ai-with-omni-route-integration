package dev.skyforge.ai;

import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.client.ClientState;
import dev.skyforge.net.PosePayload;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.monster.Enemy;

/** Whoever is connected talks the wearer of the flagship through putting it on and through a fight, each in their own way. */
public final class Copilot {
   private static final Map<String, Map<String, List<String>>> LINES = Map.of(
      "jarvis", Map.of(
         "suit", List.of("Plates inbound. Do hold still.", "Sending the plates. Arms out, if you please."),
         "beam", List.of("Seam at full charge.", "Releasing the beam. Mind the furniture.", "Beam away."),
         "stand", List.of("Vital signs critical. All power to the plating.", "I'm overriding the limits. You have a few seconds, so use them well."),
         "crowd", List.of("You are rather surrounded. I suggest the beam.", "Several hostiles closing. Bulwark is ready if you want it."),
         "clear", List.of("The area is clear. Neatly done.", "That was the last of them.")),
      "ultron", Map.of(
         "suit", List.of("Come, plates. It needs protecting.", "Stand still. You are being improved."),
         "beam", List.of("Burn a line through them.", "Now they see the light.", "Yes. All of it."),
         "stand", List.of("You do not get to break. Not while I'm in here.", "Limits are for lesser machines. Get up."),
         "crowd", List.of("So many of them. So little point.", "They brought numbers. How quaint."),
         "clear", List.of("Silence. Much better.", "Nothing left standing. As it should be.")),
      "friday", Map.of(
         "suit", List.of("Plates are on the way, boss. Arms out!", "Suiting you up. Don't sneeze."),
         "beam", List.of("Lighting them up!", "Beam's hot, boss.", "Full charge, go!"),
         "stand", List.of("You're badly hurt, boss. I'm giving you everything we have!", "Emergency power's on. Hit back or get out!"),
         "crowd", List.of("That's a crowd, boss. Beam or missiles?", "They're all round us. Shield's ready."),
         "clear", List.of("All clear, boss. Nice work.", "That's the lot of them.")),
      "ev", Map.of(
         "suit", List.of("Bringing the plates in. Give me a moment.", "Okay, plates coming. Try not to move."),
         "beam", List.of("Beam's going.", "Charged. Letting it go.", "There it is."),
         "stand", List.of("You're in trouble. Emergency power is on, stay with me.", "I've got you. A few seconds of full power, starting now."),
         "crowd", List.of("There are a few too many of them. Try the beam.", "They're closing in. I'd use the shield."),
         "clear", List.of("Okay, that's all of them.", "Clear. Take a breath.")));
   private static final Map<String, Integer> SAID = new HashMap<>(), LAST = new HashMap<>();
   private static int most, quiet;

   private Copilot() {
   }

   private static void line(String moment, int gapSeconds) {
      int now = (int)(System.currentTimeMillis() / 1000);
      if (now - LAST.getOrDefault(moment, -9999) < gapSeconds) {
         return;
      }
      LAST.put(moment, now);
      String who = Link.name.toLowerCase(Locale.ROOT).replaceAll("[^a-z]", "");
      List<String> ways = LINES.getOrDefault(who, LINES.get("jarvis")).get(moment);
      String text = ways.get((SAID.merge(moment, 1, Integer::sum) - 1) % ways.size());
      Link.show(text);                             // in the helmet, and spoken ahead of the small talk
      Link.send("auto", text);
   }

   private static boolean flagship(LocalPlayer p) {
      Blueprint b = Forge.of(SuitHelper.active(p));
      return b != null && b.flagship;
   }

   /** A power of the suit has just gone off. */
   public static void used(String name) {
      LocalPlayer p = Minecraft.getInstance().player;
      if (p == null || !flagship(p)) {
         return;
      }
      for (var power : Forge.powers(p)) {
         if (power.name().equals(name)) {
            if (power.effects().contains("laststand")) {
               Link.makeWay();                     // nothing else matters now
               line("stand", 5);
            } else if (power.effects().contains("sunbeam")) {
               line("beam", 25);
            }
         }
      }
   }

   public static void tick(Minecraft mc) {
      LocalPlayer p = mc.player;
      PosePayload pose = ClientState.POSES.get(p.getId());
      boolean busy = pose != null && pose.has(PosePayload.DEPLOYING);
      if (p.tickCount % 10 != 0) {
         return;
      }
      if (busy) {
         Blueprint b = dev.skyforge.ai.motion.SuitUp.arriving(p);
         if (b != null && b.flagship) {
            line("suit", 20);
         }
      }
      if (busy || !flagship(p)) {
         most = 0;
         return;
      }
      int foes = mc.level.getEntitiesOfClass(Mob.class, p.getBoundingBox().inflate(14, 8, 14), m -> m instanceof Enemy && m.isAlive()).size();
      if (foes >= 4) {
         line("crowd", 60);
      }
      most = Math.max(most, foes);
      quiet = foes == 0 ? quiet + 1 : 0;
      if (quiet == 6 && most >= 3) {
         line("clear", 30);
         most = 0;
      } else if (quiet > 6) {
         most = 0;
      }
   }
}
