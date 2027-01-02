package dev.skyforge.ai.motion;

import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/**
 * The sound, steam and light of a suit closing. The body itself is left to the game.
 */
public final class Dress {
   private static final Map<Integer, Dress> ALL = new HashMap<>();

   private Suit last;
   private boolean known;
   private int settle = 100;

   private Dress() {
   }

   static void clear() {
      ALL.clear();
   }

   static void tick(Minecraft mc) {
      for (Player p : mc.level.players()) {
         ALL.computeIfAbsent(p.getId(), k -> new Dress()).body(mc, p);
      }
      if (mc.level.getGameTime() % 200 == 0) {
         ALL.keySet().removeIf(id -> mc.level.getEntity(id) == null);
      }
   }

   private void body(Minecraft mc, Player p) {
      Suit now = SuitHelper.active(p);
      settle++;
      if (known && now != null && last == null && !now.nano() && !SuitUp.welded(p)) {
         settle = 0;
      }
      known = true;
      last = now;
      if (settle == 2) {
         Shots.ring(p.position().add(0, 0.1, 0), new Vec3(0, 1, 0), Motion.color(p), 0.3F, 2.4F, 10);
         steam(p, 7);
         Motion.sound(p, SoundEvents.IRON_TRAPDOOR_CLOSE, 0.5F, 0.7F);
      } else if (settle == 9) {
         Motion.sound(p, ModContent.SERVO.get(), 0.5F, 1.5F);
      }
      float on = Loom.on(p, 0);
      if (on == 1) {
         Vec3 look = Vec3.directionFromRotation(0, p.yBodyRot);
         Shots.ring(p.position().add(look.scale(0.35)).add(0, 1.25, 0), look, Motion.color(p), 0.05F, 0.85F, 9);
      } else if (on == Loom.ALL_ON) {
         steam(p, 5);
      }
   }

   /** Two breaths of it, out of the joints at the shoulders. */
   private static void steam(Player p, int count) {
      for (int side = -1; side <= 1; side += 2) {
         Vec3 way = Vec3.directionFromRotation(0, p.yBodyRot + side * 90), at = p.position().add(0, 1.35, 0).add(way.scale(0.35));
         for (int i = 0; i < count; i++) {
            Puffs.add(at, way.scale(0.05 + 0.012 * i).add(0, 0.02 + p.getRandom().nextDouble() * 0.03, 0), 0.01F, 0.03F, 0.2F, 12 + i, 0, 0.92F, 0.35F);
         }
      }
   }
}
