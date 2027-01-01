package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.client.gfx.Gfx;
import net.minecraft.util.Mth;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * The thruster flame: a slim jet, white-hot and blue at the nozzle, running to gold at the tip when it works hard.
 * Idling it is a short soft blue plume. Bright knots stand in it at full power, and it spits when the suit is iced or empty.
 */
public final class Jets {
   private static final int SIDES = 9, RINGS = 11;

   /** The colour of the suit being drawn, or -1 for the usual blue and gold. */
   public static int flame = -1;

   /** Whose flames are being drawn, and how many so far. */
   public static int who, count;

   private Jets() {
   }

   /** Blue to orange by way of a pale violet: straight across would turn green. */
   private static int warm(int cold, int hot, float push) {
      int between = mix(mix(cold, hot, 0.5F), 0xFFD8E8, 0.6F);
      float k = Mth.clamp(push * 1.6F, 0, 1);
      return k < 0.5F ? mix(cold, between, k * 2) : mix(between, hot, k * 2 - 1);
   }

   /** A flame that isn't a thruster's. */
   public static boolean other(PoseStack pose, float radius, float length, int[] ramp, float alpha, float time, float seed, float wild) {
      int[] heat = ramp == dev.skyforge.client.Draw.BASE ? new int[]{0xE8F6FF, 0x8CC8FF, 0x3E7CFF, 0x1E3CC8} : new int[]{0xFFF6D8, 0xFFC04A, 0xFF7418, 0xA81E06};
      return Flames.jet(pose, length, radius * 1.15F, heat, alpha, time, seed, wild, 0, false);
   }

   public static void plume(PoseStack pose, VertexConsumer vc, float throttle, float size, float time) {
      float push = Mth.clamp((throttle - 0.3F) / 0.6F, 0, 1);
      float beat = 1 + 0.05F * Mth.sin(time * 2.9F) + 0.04F * Mth.sin(time * 5.3F + 1);
      float big = dev.skyforge.ai.view.Look.of(dev.skyforge.ai.view.Look.FIRE);
      float length = big * (Mth.lerp(push, 0.5F, 1.25F) * Math.min(1, throttle * 4) + Math.max(0, throttle - 1) * 0.7F) * size * beat;
      float wide = big * Mth.lerp(push, 0.088F, 0.106F) * size;
      int[] heat = flame >= 0 ? new int[]{0xFFFFFF, mix(flame, 0xFFFFFF, 0.5F), flame, mix(flame, 0x300008, 0.45F)}
         : new int[]{0xE6F6FF, warm(0x86C6FF, 0xFFD070, push), warm(0x3C82FF, 0xFF7E1C, push), warm(0x1A3CC8, 0xC02606, push)};
      boolean palm = size == 0.6F;                  // the size the suits ask for at a hand
      pose.pushPose();
      if (palm) {
         pose.translate(0, -1.1F / 16, 0);          // starts inside the hand, not under it
      }
      boolean taken = Flames.jet(pose, length * 1.45F, wide * (palm ? 1.15F : 1.2F), heat, 0.35F + 0.65F * push, time, count, 0.5F, who * 16 + ++count, palm);
      pose.popPose();
      if (taken) {
         return;
      }
      if (flame >= 0) {                             // its own: a longer white needle in a coloured sheath, blue only at the very end
         length *= 1.25F;
         int deep = mix(flame, 0x2A3FC0, 0.6F);
         cone(vc, pose, wide * 1.7F, length, 0.24F + 0.12F * push, time, 0, 0.4F, flame, mix(flame, deep, 0.5F), 0x2A3FC0);
         cone(vc, pose, wide * 0.95F, length * 0.8F, 0.7F, time * 1.3F, 2, 0.2F, mix(flame, 0xFFFFFF, 0.6F), flame, deep);
         cone(vc, pose, wide * 0.6F, length * 0.65F, 1, time * 1.7F, 4, 0.06F, 0xFFFFFF, 0xFFFFFF, mix(flame, 0xFFFFFF, 0.5F));
         return;
      }
      int tip = mix(0x3E8CFF, 0xFFA02A, push), end = mix(0x1C48E0, 0xFF5A12, push);
      // the loose outer flame, the jet itself, and the needle of white in the middle
      cone(vc, pose, wide * 1.55F, length, 0.20F + 0.12F * push, time, 0, 0.55F, 0x2E7BFF, tip, end);
      cone(vc, pose, wide, length * 0.86F, 0.62F, time * 1.3F, 2, 0.28F, 0x8FDcFF, mix(0x55A8FF, 0xFFC860, push), tip);
      cone(vc, pose, wide * 0.52F, length * 0.55F, 0.95F, time * 1.7F, 4, 0.1F, 0xFFFFFF, 0xD8F6FF, mix(0x70C0FF, 0xFFE2A0, push));
      if (push > 0.35F) {
         for (int i = 0; i < 3; i++) {
            float at = length * (0.13F + i * 0.13F) + 0.012F * Mth.sin(time * 3.1F + i);
            knot(vc, pose, at, wide * (0.62F - i * 0.13F), (push - 0.35F) * (1.1F - i * 0.28F));
         }
      }
   }

   private static void cone(VertexConsumer vc, PoseStack pose, float radius, float length, float alpha, float time, float seed, float wild, int a, int b, int c) {
      Matrix4f m = pose.last().pose();
      boolean world = Gfx.inLevel();
      int sides = SIDES, rings = RINGS;
      if (world && m.transformPosition(new Vector3f()).length() > 40) {
         sides = 5;
         rings = 4;
      }
      Vector3f probe = new Vector3f();
      float[][] before = null;
      int was = 0;
      float faded = 0;
      for (int r = 0; r <= rings; r++) {
         float t = r / (float)rings;
         float body = (0.8F + 0.42F * Mth.sin(Math.min(1, t * 3.2F) * Mth.PI * 0.62F)) * (float)Math.pow(1 - t, 0.72);
         float dx = (Mth.sin(time * 1.5F - t * 8 + seed) + 0.5F * Mth.sin(time * 3.7F - t * 15)) * radius * wild * t * t;
         float dz = (Mth.cos(time * 1.3F - t * 7 + seed) + 0.5F * Mth.sin(time * 3.1F - t * 13 + 2)) * radius * wild * t * t;
         float[][] ring = new float[sides][];
         for (int s = 0; s < sides; s++) {
            float turn = s * Mth.TWO_PI / sides;
            float lick = 1 + 0.22F * t * Mth.sin(turn * 3 + time * 2.3F - t * 14 + seed);
            ring[s] = new float[]{dx + Mth.cos(turn) * radius * body * lick, t * length, dz + Mth.sin(turn) * radius * body * lick};
         }
         int rgb = t < 0.4F ? mix(a, b, t / 0.4F) : mix(b, c, (t - 0.4F) / 0.6F);
         float al = alpha * (float)Math.pow(1 - t, 0.7);
         if (world) {                               // thins out right in front of the eyes
            float near = Mth.clamp((m.transformPosition(dx, t * length, dz, probe).length() - 1.2F) / 2, 0, 1);
            al *= near * near * (3 - 2 * near);
         }
         if (before != null) {
            for (int s = 0; s < sides; s++) {
               int n = (s + 1) % sides;
               v(vc, m, before[s], was, faded);
               v(vc, m, before[n], was, faded);
               v(vc, m, ring[n], rgb, al);
               v(vc, m, ring[s], rgb, al);
            }
         }
         before = ring;
         was = rgb;
         faded = al;
      }
   }

   /** A bright bead where the jet squeezes itself. */
   private static void knot(VertexConsumer vc, PoseStack pose, float y, float r, float alpha) {
      Matrix4f m = pose.last().pose();
      float near = Gfx.inLevel() ? Mth.clamp((m.transformPosition(0, y, 0, new Vector3f()).length() - 1.2F) / 2, 0, 1) : 1;
      float al = Mth.clamp(alpha, 0, 1) * near, h = r * 0.95F;
      for (int s = 0; s < 6; s++) {
         float p = s * Mth.TWO_PI / 6, q = (s + 1) * Mth.TWO_PI / 6;
         float[] left = {Mth.cos(p) * r, y, Mth.sin(p) * r}, right = {Mth.cos(q) * r, y, Mth.sin(q) * r};
         for (int k = -1; k <= 1; k += 2) {
            float[] end = {0, y + k * h, 0};
            v(vc, m, left, 0xBFEaFF, al * 0.25F);
            v(vc, m, right, 0xBFEaFF, al * 0.25F);
            v(vc, m, end, 0xFFFFFF, al);
            v(vc, m, end, 0xFFFFFF, al);
         }
      }
   }

   private static void v(VertexConsumer vc, Matrix4f m, float[] p, int rgb, float a) {
      vc.addVertex(m, p[0], p[1], p[2]).setColor(rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255, (int)(Mth.clamp(a, 0, 1) * 255));
   }

   static int mix(int a, int b, float t) {
      int r = (int)Mth.lerp(t, a >> 16 & 255, b >> 16 & 255), g = (int)Mth.lerp(t, a >> 8 & 255, b >> 8 & 255), l = (int)Mth.lerp(t, a & 255, b & 255);
      return r << 16 | g << 8 | l;
   }
}
