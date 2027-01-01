package dev.skyforge.ai.motion;

import dev.skyforge.ai.heart.ParkedSuit;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/**
 * What the wearer's body does while a suit goes on or comes off. A hand to the heart, arms out for the metal to run down, a roll of the shoulders when it has
 * closed. It never runs on a body that is flying, and the legs are left to the game as soon as they want to walk.
 */
public final class Dress {
   private static final int SETTLE = 20;
   private static final Map<Integer, Dress> ALL = new HashMap<>();

   private Suit last;
   private boolean known;
   private int settle = 100;
   private float out, outOld;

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
      // a parked suit closing round them, or opening to let them go
      float want = 0;
      for (ParkedSuit s : mc.level.getEntitiesOfClass(ParkedSuit.class, p.getBoundingBox().inflate(0.35, 0.2, 0.35))) {
         want = Math.max(want, s.open(1));
      }
      outOld = out;
      out += (want - out) * 0.5F;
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

   private static float smooth(float k) {
      k = Mth.clamp(k, 0, 1);
      return k * k * (3 - 2 * k);
   }

   /** Up between a and b, down again between c and d. */
   private static float over(float t, float a, float b, float c, float d) {
      return smooth((t - a) / (b - a)) * (1 - smooth((t - c) / (d - c)));
   }

   /** For the first person: how far the arm is brought up to watch the metal run over it. */
   static float watching(Player p, float partial) {
      float t = Loom.on(p, partial);
      return t < 0 ? 0 : over(t, 5, 12, 27, 38);
   }

   private static void set(ModelPart p, float k, float x, float y, float z) {
      p.xRot = Mth.lerp(k, p.xRot, x);
      p.yRot = Mth.lerp(k, p.yRot, y);
      p.zRot = Mth.lerp(k, p.zRot, z);
   }

   public static void pose(PlayerModel<?> m, LivingEntity e, float partial) {
      Dress d = ALL.get(e.getId());
      if (d == null || e.swinging || e.isUsingItem() || Motion.of(e).flight.weight(partial) > 0.05F || e.isPassenger() || e.isSleeping()) {
         return;
      }
      float on = Loom.on((Player)e, partial), off = Loom.off((Player)e, partial), done = d.settle + partial, out = Mth.lerp(partial, d.outOld, d.out);
      if (on < 0 && off < 0 && done >= SETTLE && out < 0.02F) {
         return;
      }
      boolean still = e.onGround() && !e.isCrouching() && e.walkAnimation.speed(partial) < 0.1F;
      float time = e.tickCount + partial;
      if (on >= 0) {
         float press = over(on, 0, 3, 6, 11), wide = over(on, 7, 15, 28, 37), set = over(on, 30, 36, 39, 48), hum = Mth.sin(time * 2.3F) * 0.02F * wide;
         chest(m, press);
         set(m.rightArm, wide, -0.28F + hum, 0, 0.92F);
         set(m.leftArm, wide, -0.28F - hum, 0, -0.92F);
         m.head.xRot = Mth.lerp(wide, m.head.xRot, on < 20 ? 0.3F : Mth.lerp(smooth((on - 20) / 8), 0.3F, -0.3F));      // watches it go down the arms, then up for the helmet
         set(m.rightArm, set, -0.32F, 0, 0.26F);
         set(m.leftArm, set, -0.32F, 0, -0.26F);
         m.head.xRot = Mth.lerp(set, m.head.xRot, 0.1F);
         if (still) {
            float stand = Math.max(wide, set);
            m.body.xRot -= wide * 0.07F;
            set(m.rightLeg, stand, 0.06F, 0, 0.13F);
            set(m.leftLeg, stand, -0.06F, 0, -0.13F);
         }
      } else if (off >= 0) {
         float wide = over(off, 0, 4, 9, 15), press = over(off, 11, 16, 24, 31);
         set(m.rightArm, wide, 0.12F, 0, 0.62F);
         set(m.leftArm, wide, 0.12F, 0, -0.62F);
         m.head.xRot = Mth.lerp(wide, m.head.xRot, -0.2F);
         chest(m, press);
      } else {
         if (out > 0.02F) {
            set(m.rightArm, out, 0, 0, 0.42F);
            set(m.leftArm, out, 0, 0, -0.42F);
         }
         if (done < SETTLE) {                     // the weight of it comes on, and the shoulders take it
            float sag = over(done, 0, 3, 5, 10), up = over(done, 7, 11, 13, 20);
            set(m.rightArm, sag, 0.2F, 0, 0.3F);
            set(m.leftArm, sag, 0.2F, 0, -0.3F);
            m.head.xRot = Mth.lerp(sag, m.head.xRot, 0.5F);
            set(m.rightArm, up, -0.5F, 0, 0.3F);
            set(m.leftArm, up, -0.5F, 0, -0.3F);
            m.head.xRot = Mth.lerp(up, m.head.xRot, -0.08F);
            if (still) {
               m.body.xRot += sag * 0.12F;
               set(m.rightLeg, Math.max(sag, up), 0.08F, 0, 0.1F);
               set(m.leftLeg, Math.max(sag, up), -0.08F, 0, -0.1F);
            }
         }
      }
      m.hat.copyFrom(m.head);
      m.jacket.copyFrom(m.body);
      m.rightSleeve.copyFrom(m.rightArm);
      m.leftSleeve.copyFrom(m.leftArm);
      m.rightPants.copyFrom(m.rightLeg);
      m.leftPants.copyFrom(m.leftLeg);
   }

   private static void chest(PlayerModel<?> m, float k) {
      set(m.rightArm, k, -1.02F, -0.82F, 0);
      set(m.leftArm, k * 0.7F, 0.12F, 0, -0.14F);
      m.head.xRot = Mth.lerp(k, m.head.xRot, 0.5F);
   }
}
