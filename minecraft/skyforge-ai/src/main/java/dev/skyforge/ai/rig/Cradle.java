package dev.skyforge.ai.rig;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.motion.SuitUp;
import dev.skyforge.client.Draw;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.deploy.CradleBlock;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/**
 * The Assembly Cradle at work. Four arms with hands fetch plates from the rim, turn them, press them on and go back for the
 * next; two with torches follow and weld. With nobody in it they stretch, flex their fingers and look at each other.
 */
public final class Cradle {
   private static final float ROOT = 1.35F;

   private Cradle() {
   }

   private static final int FIT = 56;
   /** For each cradle: was the one standing in it suited at the last look, and when did a suit close round them. */
   private static final java.util.Map<CradleBlock.Entity, long[]> FITTED = new java.util.WeakHashMap<>();

   /** A suit that was called closes round its pilot by itself. The cradle still checks and tightens every plate: how far along that is, or -1. */
   private static float fitting(CradleBlock.Entity be, Player p, float partial) {
      long now = be.getLevel().getGameTime();
      long[] k = FITTED.computeIfAbsent(be, x -> new long[]{1, -1000});
      if (p == null) {
         k[0] = 1;
         return -1;
      }
      boolean suited = SuitHelper.active(p) != null;
      if (suited && k[0] == 0) {
         k[1] = now;
      }
      k[0] = suited ? 1 : 0;
      float t = (now - k[1] + partial) / FIT;
      return suited && t >= 0 && t < 1 ? t : -1;
   }

   private static Player on(CradleBlock.Entity be) {
      for (Player p : be.getLevel().players()) {
         if (p.blockPosition().equals(be.getBlockPos())) {
            return p;
         }
      }
      return null;
   }

   private static float smooth(float t) {
      t = Mth.clamp(t, 0, 1);
      return t * t * (3 - 2 * t);
   }

   private static float height(Player p) {
      return SuitHelper.worn(p, EquipmentSlot.FEET) == null ? 0.38F : SuitHelper.worn(p, EquipmentSlot.LEGS) == null ? 0.85F : SuitHelper.worn(p, EquipmentSlot.CHEST) == null ? 1.35F : 1.8F;
   }

   public static void render(CradleBlock.Entity be, float partial, PoseStack pose, MultiBufferSource buffers, int light) {
      float time = be.getLevel().getGameTime() % 100000 + partial, step = Mth.clamp(time - be.lastTime, 0, 2), ease = 1 - (float)Math.pow(0.76, step);
      if (!Gfx.mirroring) {
         be.lastTime = time;
      }
      Player in = SuitUp.inside(be.getBlockPos(), be.getLevel());
      Player here = in != null ? in : on(be);
      float fit = in != null ? -1 : fitting(be, here, partial);
      if (fit >= 0) {
         in = here;
      }
      boolean busy = in != null, near = !busy && Minecraft.getInstance().player != null && Minecraft.getInstance().player.distanceToSqr(Vec3.atCenterOf(be.getBlockPos())) < 20;
      float y = !busy ? 0 : fit >= 0 ? 0.35F + 1.45F * fit : height(in);
      Blueprint b = !busy ? null : fit >= 0 ? dev.skyforge.ai.forge.Forge.of(SuitHelper.active(in)) : SuitUp.arriving(in);
      int glow = b == null ? 0x5BD0FF : b.glow;
      pose.pushPose();
      pose.translate(0.5, 0, 0.5);
      for (int i = 0; i < 6; i++) {
         boolean torch = i % 3 == 2, plate = false;
         float wantR, wantY, swing, grip, roll, lit = busy ? 0.7F : 0.25F;
         if (busy && torch) {
            float jab = Math.max(0, Mth.sin(time * 0.42F + i));
            wantR = 0.62F - 0.14F * jab;
            wantY = y + 0.2F * Mth.sin(time * 0.17F + i);
            swing = 0.16F * Mth.sin(time * 0.23F + i * 2);
            grip = -1;
            roll = time * 0.05F;
            lit = jab > 0.7F ? 1 : 0.1F;
         } else if (busy) {
            // one trip: out to the rim, hand shuts on a plate, in, press, open, back
            float t = (time / 20 + i * 0.27F) % 1;
            float close = smooth(t / 0.16F) * (1 - smooth((t - 0.66F) / 0.1F)), go = smooth((t - 0.18F) / 0.3F) * (1 - smooth((t - 0.76F) / 0.22F)), press = smooth((t - 0.48F) / 0.06F) * (1 - smooth((t - 0.6F) / 0.06F));
            wantR = Mth.lerp(go, 1.16F, 0.56F) - 0.08F * press;
            wantY = Mth.lerp(go, 0.62F, y) + 0.22F * Mth.sin(go * Mth.PI);
            swing = (1 - go) * 0.5F * (i % 2 == 0 ? 1 : -1);
            grip = close;
            roll = (1 - go) * Mth.HALF_PI + (1 - press) * 0.3F * Mth.sin(time * 0.1F + i);
            plate = t > 0.1F && t < 0.66F;
            lit = press > 0.5F ? 1 : 0.5F;
         } else {
            float own = time * 0.03F + i * 1.9F, wave = Mth.sin(time * 0.045F - i * Mth.TWO_PI / 6);
            wantR = 0.92F + 0.16F * Mth.sin(own) - (near ? 0.16F : 0);
            wantY = (near ? 1.15F : 0.82F) + 0.34F * wave;
            swing = 0.3F * Mth.sin(own * 0.7F);
            grip = torch ? -1 : 0.5F + 0.5F * Mth.sin(time * 0.09F + i * 2.4F);
            roll = 0.9F * Mth.sin(own * 0.9F + 1);
            lit = torch ? 0 : 0.3F + 0.3F * wave;
         }
         be.reach[i] += (wantR - be.reach[i]) * ease;
         be.height[i] += (wantY - be.height[i]) * ease;
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(i * 60));
         Arm.draw(pose, buffers, light, ROOT, be.reach[i], be.height[i], swing, grip, roll, plate, torch ? 0xFFB45A : glow, lit);
         pose.popPose();
         if (busy && lit >= 1 && !Gfx.mirroring && !Minecraft.getInstance().isPaused() && be.getLevel().random.nextInt(torch ? 4 : 9) == 0) {
            double a = Math.toRadians(-i * 60);
            Vec3 at = Vec3.atBottomCenterOf(be.getBlockPos()).add(Math.cos(a) * 0.36, be.height[i], Math.sin(a) * 0.36);
            be.getLevel().addParticle(ParticleTypes.ELECTRIC_SPARK, at.x, at.y, at.z, Math.cos(a) * 0.5, 0.3, Math.sin(a) * 0.5);
         }
      }
      VertexConsumer vc = Gfx.energy(buffers);
      float beat = 0.6F + 0.4F * Mth.sin(time * (busy ? 0.3F : 0.06F));
      Arm.ring(pose, vc, 0.197F, 0.40F, 0.425F, 6, 0, 1, glow, busy ? 1 : 0.6F);
      Arm.ring(pose, vc, 0.198F, 0.30F, 0.32F, 32, time * (busy ? 0.12F : 0.02F), 0.72F, glow, 0.8F);
      Arm.ring(pose, vc, 0.03F, 1.02F, 1.05F, 6, 0, 1, glow, 0.35F + 0.3F * beat);
      for (int i = 0; i < 6; i++) {                                  // a light runs from each foot to the middle
         float a = i * 60 * Mth.DEG_TO_RAD, t = (time * (busy ? 0.05F : 0.012F) + i / 6F) % 1, r = Mth.lerp(t, 1.15F, 0.52F);
         Draw.beam(vc, pose, new Vec3(Mth.cos(a) * 1.1, 0.02, Mth.sin(a) * 1.1), new Vec3(Mth.cos(a) * 0.55, 0.02, Mth.sin(a) * 0.55), 0.014F, glow, 0.3F);
         pose.pushPose();
         pose.translate(Mth.cos(a) * r, 0.04, Mth.sin(a) * r);
         Draw.orb(vc, pose, 0.04F, glow, 0.9F);
         pose.popPose();
      }
      if (busy) {
         for (int i = 0; i < 2; i++) {                               // the collar of light that marks the piece being fitted
            float up = y + 0.08F * Mth.sin(time * 0.2F + i * 3);
            Arm.ring(pose, vc, up + (i - 0.5F) * 0.3F, 0.56F, 0.575F, 40, time * (i == 0 ? 0.1F : -0.1F), 0.78F, glow, 0.85F);
         }
      } else {
         // a slow scan, so an empty cradle still looks awake
         float h = 0.25F + 1.75F * (0.5F + 0.5F * Mth.sin(time * 0.025F));
         Arm.ring(pose, vc, h, 0.44F, 0.447F, 40, 0, 1, glow, near ? 0.6F : 0.28F);
      }
      pose.popPose();
   }
}
