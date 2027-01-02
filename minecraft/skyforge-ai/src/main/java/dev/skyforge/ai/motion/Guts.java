package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.Parts;
import net.minecraft.util.Mth;

/** The blasters' parts. Pixels: y runs down the forearm to the muzzle, -z is away from the arm. Each part knows which stretch of the unfolding is its own. */
final class Guts {
   private static final int BRIGHT = 0xFFC8D0DA;
   private final Mech m;
   private final PoseStack pose;
   private final Arsenal.Now n;
   private final float time;
   private final int main, trim;

   Guts(Mech m, PoseStack pose, Arsenal.Now n, float time) {
      this.m = m;
      this.pose = pose;
      this.n = n;
      this.time = time;
      main = n.paint().main();
      trim = n.paint().trim();
   }

   // ── building blocks ──

   private void at(float x, float y, float z) {
      pose.pushPose();
      pose.translate(x / 16, y / 16, z / 16);
   }

   private void end() {
      pose.popPose();
   }

   /** An eight-sided tube: two square ones, one turned. */
   private void tube(float y0, float y1, float r, float taper, int c) {
      if (y1 - y0 < 0.05F) {
         return;
      }
      float k = r * 0.92F;
      m.box(-k, y0, -k, k, y1, k, taper, c);
      pose.pushPose();
      pose.mulPose(Axis.YP.rotationDegrees(45));
      m.box(-k, y0 + 0.01F, -k, k, y1 - 0.01F, k, taper, c);
      pose.popPose();
   }

   private void glow(float y0, float y1, float r, float bright) {
      if (y1 - y0 > 0.03F) {
         m.lamp(-r, y0, -r, r, y1, r, n.glow(), bright);
      }
   }

   /** A ring of plates round y, each with a lamp on its outside. */
   private void hoop(float y, float r, int count, float size, float high, float turn, int c, float bright) {
      for (int i = 0; i < count; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotation(turn + i * Mth.TWO_PI / count));
         pose.translate(0, y / 16, r / 16);
         m.box(-size, -high, -0.18F, size, high, 0.18F, 1, c);
         m.lamp(-size * 0.55F, -high * 0.45F, 0.1F, size * 0.55F, high * 0.45F, 0.27F, n.glow(), bright);
         pose.popPose();
      }
   }

   /** Light only, hanging in the air in front of the muzzle. */
   private void halo(float y, float r, int count, float size, float turn, float bright) {
      for (int i = 0; i < count; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotation(turn + i * Mth.TWO_PI / count));
         pose.translate(0, y / 16, r / 16);
         m.lamp(-size, -0.1F, -0.1F, size, 0.1F, 0.1F, n.glow(), bright);
         pose.popPose();
      }
   }

   /** Sparks of light drawn in towards the chamber or the muzzle as it fills. */
   private void gather(float y, float far, int count) {
      if (!n.fine() || n.charge() < 0.06F) {
         return;
      }
      for (int i = 0; i < count; i++) {
         float roll = Mth.frac(i * 0.618F), k = Mth.frac(time * (0.04F + 0.05F * n.charge()) + roll), a = i * 2.4F + k * 2.5F, r = far * (1 - k) * (1 - k) + 0.2F, s = 0.16F * Mth.sin(k * Mth.PI) * n.charge();
         at(Mth.cos(a) * r, y + (1 - k) * 2.2F * (roll - 0.3F), Mth.sin(a) * r);
         pose.mulPose(Axis.YP.rotation(a));
         m.lamp(-s, -s, -s, s, s, s, i % 3 == 0 ? 0xFFFFFFFF : n.glow(), 1);
         end();
      }
   }

   /** Where the muzzle has just been drawn, in whatever space it was drawn in. */
   org.joml.Vector3f mouth;

   /** How wide this weapon's mouth is, and how far its parts have come out. */
   float bore = 0.6F, fitted;

   /** Barrel and muzzle, built onto wherever this weapon ends. Returns where it ends now. */
   private float fit(float y) {
      float on = fitted, r = bore;
      if (n.has(Parts.LONG)) {
         float far = 3.2F * on;
         tube(y - 1.2F, y - 0.2F, r * 1.3F, 1, trim);
         tube(y - 0.6F, y + far, r * 0.95F, 0.94F, BRIGHT);
         for (int i = 0; i < 3; i++) {
            m.lamp(-r * 1.02F, y + far * (0.18F + i * 0.26F), -0.13F, r * 1.02F, y + far * (0.3F + i * 0.26F), 0.13F, n.glow(), lit(0) * on * (n.charge() * 3 > i ? 1 : 0.4F));
         }
         tube(y + far - 0.5F * on, y + far + 0.1F, r * 1.18F, 1, Mech.DARK);
         y += far;
      } else if (n.has(Parts.HEAVY)) {
         tube(y - 3.1F, y + 0.35F * on, r * (1 + 0.5F * on), 0.96F, main);
         tube(y - 2.7F, y - 2.1F, r * (1 + 0.68F * on), 1, Mech.DARK);
         tube(y - 0.7F, y - 0.1F, r * (1 + 0.68F * on), 1, Mech.DARK);
         for (int s = -1; s <= 1; s += 2) {
            m.lamp(s * r * 1.55F - 0.1F, y - 1.9F, -0.16F, s * r * 1.55F + 0.1F, y - 0.9F, 0.16F, n.glow(), lit(0.1F) * on);
         }
      } else if (n.has(Parts.SHORT)) {
         tube(y - 0.9F, y + 0.2F, r * (1 + 0.35F * on), 1, trim);
      } else if (n.has(Parts.SPLIT)) {
         for (int s = -1; s <= 1; s += 2) {
            at(s * (r + 0.75F) * on, 0, 0.1F);
            pose.mulPose(Axis.ZP.rotation(s * -0.09F * on));
            tube(y - 3.4F, y - 1.6F, 0.5F, 1, Mech.DARK);
            tube(y - 2, y - 0.2F, 0.34F, 1, BRIGHT);
            glow(y - 0.25F, y - 0.08F, 0.22F, lit(0.1F) * on);
            end();
         }
         m.box(-(r + 1) * on, y - 2.8F, -0.25F, (r + 1) * on, y - 2.2F, 0.3F, 1, trim);
      }
      if (n.has(Parts.FOCUS)) {                                             // four fingers holding a lens; it slides out as it fills
         float out = (1.5F + 0.7F * n.charge()) * on;
         for (int i = 0; i < 4; i++) {
            pose.pushPose();
            pose.mulPose(Axis.YP.rotationDegrees(45 + i * 90));
            pose.translate(0, y / 16, r * 1.1F / 16);
            pose.mulPose(Axis.XP.rotation(-0.12F));
            m.box(-0.16F, -0.5F, -0.14F, 0.16F, out + 0.25F, 0.14F, 0.7F, Mech.DARK);
            pose.popPose();
         }
         m.lamp(-r * 0.75F, y + out - 0.09F, -r * 0.75F, r * 0.75F, y + out + 0.09F, r * 0.75F, n.glow(), on * (0.25F + 0.5F * n.charge()) * n.flick());
         y += out * 0.6F;
      } else if (n.has(Parts.ARC)) {                                        // three horns with sparks jumping between their tips
         float[][] tip = new float[3][];
         for (int i = 0; i < 3; i++) {
            float a = i * Mth.TWO_PI / 3 + 0.5F, wide = r * 0.9F + 1.15F * on;
            pose.pushPose();
            pose.mulPose(Axis.YP.rotation(a));
            pose.translate(0, y / 16, r * 0.9F / 16);
            pose.mulPose(Axis.XP.rotation(0.55F * on));
            m.box(-0.2F, -0.6F, -0.2F, 0.2F, 2 * on, 0.2F, 0.45F, trim);
            m.lamp(-0.14F, 1.8F * on, -0.14F, 0.14F, 2.15F * on, 0.14F, n.glow(), on * n.flick());
            pose.popPose();
            tip[i] = new float[]{Mth.sin(a) * wide, y + 1.75F * on, Mth.cos(a) * wide};
         }
         int beat = Mth.floor(time * 0.8F), i = Math.floorMod(beat, 3), k = (i + 1) % 3;
         if (Mth.frac(Mth.sin(beat * 12.9F) * 4375.5F) < 0.35F + 0.6F * n.charge()) {
            for (int j = 0; j < 7; j++) {
               float t = (j + 0.5F) / 7, w = Mth.sin(t * Mth.PI) * 0.45F, x = Mth.frac(Mth.sin(beat * 7.1F + j * 3.7F) * 917.3F) - 0.5F, u = Mth.frac(Mth.sin(beat * 5.3F + j * 9.1F) * 531.9F) - 0.5F;
               at(Mth.lerp(t, tip[i][0], tip[k][0]) + x * w, Mth.lerp(t, tip[i][1], tip[k][1]) + u * w, Mth.lerp(t, tip[i][2], tip[k][2]));
               m.lamp(-0.13F, -0.13F, -0.13F, 0.13F, 0.13F, 0.13F, j % 2 == 0 ? 0xFFFFFFFF : n.glow(), on);
               end();
            }
         }
      } else if (n.has(Parts.GRAVITON)) {                                   // two rings turning against each other round a dark heart
         float high = y + 1.3F * on;
         hoop(high, r + 0.95F * on, 6, 0.42F, 0.2F, n.spin() * 1.3F + time * 0.04F, Mech.DARK, lit(0.2F) * on);
         halo(high + 0.1F, (r + 0.5F) * on * (1 - 0.35F * n.charge()), 5, 0.22F, -n.spin() * 2 - time * 0.09F, lit(0.2F) * on);
         at(0, high, 0);
         pose.mulPose(Axis.YP.rotation(time * 0.13F));
         pose.mulPose(Axis.XP.rotation(time * 0.09F));
         float k = (0.3F + 0.3F * n.charge()) * on;
         m.box(-k, -k, -k, k, k, k, 1, 0xFF08060E);
         end();
         y += 1.2F * on;
      } else if (n.has(Parts.SHOCK)) {                                      // a flared mouth, cut open at the sides
         tube(y - 0.5F, y + 1.5F * on, r * (1 + 0.25F * on), 1.3F, Mech.DARK);
         for (int s = -1; s <= 1; s += 2) {
            for (int i = 0; i < 2; i++) {
               m.lamp(s * r * 1.35F - 0.16F, y + (0.15F + i * 0.6F) * on, -0.3F, s * r * 1.35F + 0.16F, y + (0.42F + i * 0.6F) * on, 0.3F, n.glow(), lit(0.15F) * on);
            }
         }
         y += 1.2F * on;
      }
      return y;
   }

   /** The chamber on one flank of the case, the cooling on the other, and a ring for a core that is pushed too hard. */
   void flanks(boolean arm) {
      float on = n.s(0.3F, 0.8F);
      if (n.turn() > 0) {
         on = Math.max(on, n.t(0.5F, 0.9F));
      }
      if (on <= 0) {
         return;
      }
      if (n.marked() && !n.made().gun().edged()) {                          // it has found something
         float beat = 0.6F + 0.4F * Mth.sin(time * 0.9F);
         for (int s = -1; s <= 1; s += 2) {
            m.lamp(s * 1.15F - 0.16F, 8.9F, -1.5F, s * 1.15F + 0.16F, 9.3F, -1.25F, 0xFFFF4030, beat);
         }
      }
      Parts cell = n.made().part(Parts.Slot.CHAMBER), cool = n.made().part(Parts.Slot.COOLING);
      float x = 1.6F + 0.95F * on;
      switch (cell) {
         case QUICK -> {
            at(x, 0, 0.4F);
            tube(2.6F, 5, 0.55F, 1, Mech.DARK);
            for (int i = 0; i < 3; i++) {
               glow(2.9F + i * 0.7F, 3.2F + i * 0.7F, 0.66F, lit(0) * (Mth.frac(time * 0.14F - i * 0.33F) < 0.4F ? 1 : 0.35F));
            }
            tube(5, 5.5F, 0.7F, 0.8F, trim);
            end();
         }
         case LARGE -> {
            at(x + 0.45F * on, 0, 0.3F);
            tube(1.6F, 2.4F, 1.15F, 1, trim);
            tube(2.4F, 6.2F, 0.95F, 1, Mech.DARK);
            tube(6.2F, 7, 1.15F, 0.85F, main);
            for (int i = 0; i < 4; i++) {
               glow(2.8F + i * 0.85F, 3.3F + i * 0.85F, 1.02F, lit(0) * (n.charge() * 4 > i ? 1 : 0.3F));
            }
            end();
            m.box(1, 5.2F, -0.3F, x + 0.2F, 5.9F, 0.2F, 1, Mech.STEEL);
         }
         case TWIN -> {
            for (int i = 0; i < 2; i++) {                                   // they breathe in turn
               at(x + 0.1F, 0, i == 0 ? -0.55F : 0.95F);
               tube(2.2F, 6, 0.6F, 1, Mech.DARK);
               tube(5.9F, 6.5F, 0.72F, 0.8F, i == 0 ? main : trim);
               glow(2.7F, 5.4F, 0.66F, lit(0) * (0.45F + 0.55F * Mth.sin(time * 0.16F + i * Mth.PI)));
               end();
            }
         }
         default -> {
         }
      }
      switch (cool) {
         case FINS -> {
            for (int i = 0; i < 6; i++) {
               float y = 2.5F + i * 0.95F;
               at(-1.5F, y, 0.1F);
               pose.mulPose(Axis.ZP.rotation(0.25F + 0.3F * n.vent()));
               m.box(-1.5F * on, -0.13F, -1, 0, 0.13F, 1, 0.9F, i % 2 == 0 ? BRIGHT : trim);
               m.lamp(-0.5F, -0.1F, -1.06F, 0, 0.1F, 1.06F, 0xFFFF6A20, n.heat() * n.flick());
               end();
            }
         }
         case COOLANT -> {
            for (int i = 0; i < 2; i++) {
               at(-x, 0, i == 0 ? -0.5F : 1);
               tube(2.4F, 6.4F, 0.58F, 1, BRIGHT);
               tube(6.3F, 6.9F, 0.4F, 0.8F, Mech.DARK);
               float bubble = Mth.frac(time * 0.03F + i * 0.5F);
               m.lamp(-0.66F, 3, -0.24F, 0.66F, 5.9F, 0.24F, 0xFF70D8FF, (0.4F + 0.4F * n.vent()) * on);
               m.lamp(-0.7F, 3 + bubble * 2.6F, -0.3F, 0.7F, 3.3F + bubble * 2.6F, 0.3F, 0xFFFFFFFF, 0.6F * on);
               end();
            }
            m.box(-x, 6.6F, -0.2F, -0.9F, 7.1F, 0.3F, 1, Mech.DARK);
         }
         case OPEN -> {                                                     // ribs with nothing between them, and a piston going in and out
            for (int i = 0; i < 4; i++) {
               float y = 2.6F + i * 1.5F;
               m.box(-1.4F - 1.3F * on, y, -0.9F, -1.2F, y + 0.35F, 1, 1, trim);
            }
            float go = 0.9F * Mth.sin(n.spin() * 1.5F);
            m.box(-1.5F - 0.8F * on, 2.6F, -0.25F, -1.6F - 0.2F * on, 7.3F, 0.3F, 1, Mech.STEEL);
            m.box(-1.7F - 0.9F * on, 4.2F + go, -0.5F, -1.5F, 5.4F + go, 0.55F, 1, Mech.DARK);
            m.lamp(-1.5F - 0.85F * on, 2.8F, -0.1F, -1.45F - 0.25F * on, 7.1F, 0.1F, n.glow(), lit(0) * 0.8F);
            m.lamp(-1.5F - 0.85F * on, 2.8F, 0, -1.45F - 0.25F * on, 7.1F, 0.4F, 0xFFFF6A20, n.heat());
         }
         default -> {
         }
      }
      if (arm && (n.has(Parts.OVER) || n.has(Parts.HIGH))) {
         boolean over = n.has(Parts.OVER);
         pose.pushPose();
         pose.translate(0, 0, 1.3F / 16);
         hoop(1.5F, 3.5F + 0.15F * Mth.sin(time * 0.5F), over ? 5 : 3, 0.55F, 0.22F, n.spin() * 1.2F + time * (over ? 0.16F : 0.05F), Mech.DARK, lit(0.3F) * on);
         pose.popPose();
      }
   }

   /** A little white star at the muzzle that swells with the charge. */
   private void star(float y, float size) {
      if (fitted > 0) {
         y = fit(y);
      }
      mouth = pose.last().pose().transformPosition(new org.joml.Vector3f(0, (y + 0.5F) / 16, 0));
      float s = size * n.charge() * (1 + 0.12F * Mth.sin(time * 1.9F));
      if (s > 0.05F) {
         at(0, y, 0);
         pose.mulPose(Axis.YP.rotation(time * 0.3F));
         pose.mulPose(Axis.XP.rotation(time * 0.21F));
         m.lamp(-s, -s, -s, s, s, s, n.glow(), 0.9F);
         pose.mulPose(Axis.ZP.rotationDegrees(45));
         m.lamp(-s * 0.7F, -s * 0.7F, -s * 1.15F, s * 0.7F, s * 0.7F, s * 1.15F, 0xFFFFFFFF, 1);
         end();
      }
   }

   /** What every blaster folds out of: a flat case on the forearm with a strip that fills as it charges. */
   void cradle(Gun gun) {
      float up = n.s(0, 0.25F), wide = n.s(0.05F, 0.35F) * 0.5F, big = gun == Gun.PLASMA || gun == Gun.PARTICLE ? 0.35F : 0;
      m.box(-1.5F - big, 2.2F, -0.55F - 0.5F * up, 1.5F + big, 9.4F, 0.6F, 0.9F, Mech.DARK);
      for (int s = -1; s <= 1; s += 2) {                                   // the two lids slide apart to let it out
         at(s * (0.85F + wide + big), 5.8F, -0.75F - 0.4F * up);
         pose.mulPose(Axis.YP.rotation(s * (0.5F * up + 0.55F * n.vent())));
         m.box(-0.8F, -3.2F, -0.25F, 0.8F, 3.2F, 0.25F, 0.85F, s < 0 ? main : trim);
         float cells = 5 * n.charge();
         for (int i = 0; i < 5; i++) {
            m.lamp(-0.2F, -2.5F + i * 1.05F, -0.34F, 0.2F, -1.75F + i * 1.05F, -0.2F, n.glow(), n.lit(-0.15F) * (i < cells ? 1 : 0.35F));
         }
         end();
      }
      if (n.open() < 0.5F) {
         m.lamp(-0.3F, 8.3F, -0.75F, 0.3F, 8.7F, -0.5F, n.glow(), n.flick() * 0.6F * (1 - n.open() * 2));
      }
   }

   /** Side slats that stand up to let heat out, glowing from underneath. */
   private void slats(float x, float y, float z, int count, float step, float size) {
      for (int s = -1; s <= 1; s += 2) {
         for (int i = 0; i < count; i++) {
            at(s * x, y + i * step, z);
            pose.mulPose(Axis.YP.rotationDegrees(s * 90));
            pose.mulPose(Axis.XP.rotation(-1.0F * n.vent()));
            m.box(-size, -step * 0.42F, -0.12F, size, step * 0.42F, 0.12F, 1, i % 2 == 0 ? trim : Mech.STEEL);
            end();
            m.lamp(s * x - 0.12F, y + i * step - step * 0.3F, z - size * 0.8F, s * x + 0.12F, y + i * step + step * 0.3F, z + size * 0.8F, 0xFFFF6A20, n.vent() * (0.15F + n.heat()) * n.flick());
         }
      }
   }

   // ── the blasters ──

   /** Long and thin. The receiver rises, the barrel runs out in three steps, and a ring closes round the muzzle when it is full. */
   void precision() {
      float rise = n.s(0.1F, 0.4F), run = n.s(0.35F, 0.85F), kick = n.back()[0], lock = Mth.clamp((n.charge() - 0.85F) / 0.15F, 0, 1);
      at(0, 0, -1.3F - 1.1F * rise);
      m.box(-0.75F, 3, -0.8F, 0.75F, 8.6F, 1, 0.95F, main);
      m.box(-0.45F, 3.6F, -1.15F, 0.45F, 7.4F, -0.75F, 0.8F, trim);
      at(0, -kick, 0.05F);
      float end = 8.6F + 2.6F * run, far = end + 2.9F * run;
      tube(8.2F, end, 0.62F, 1, Mech.STEEL);
      tube(end - 0.3F, far, 0.42F, 0.9F, BRIGHT);
      tube(far - 0.9F * run, far, 0.6F, 1, Mech.DARK);
      for (int i = 0; i < 3; i++) {
         m.lamp(-0.68F, 8.9F + i * 0.85F * run, -0.12F, 0.68F, 9.25F + i * 0.85F * run, 0.12F, n.glow(), n.lit(0) * run * (n.charge() * 3 > i ? 1 : 0.4F));
      }
      halo(far + 0.7F, Mth.lerp(lock, 2.1F, 0.95F), 8, 0.24F, n.spin(), n.charge() * 0.9F);
      star(far + 0.4F, 0.35F);
      end();
      // the chamber turning in its window
      at(0, 5.4F, -0.9F - 0.7F * n.show());
      pose.mulPose(Axis.YP.rotation(n.spin() * 1.4F));
      m.box(-0.42F, -1, -0.42F, 0.42F, 1, 0.42F, 1, Mech.DARK);
      m.lamp(-0.48F, -0.55F, -0.22F, 0.48F, 0.55F, 0.22F, n.glow(), n.lit(0.1F));
      end();
      // sight: a small arm that swings out with a lamp of its own
      at(0.95F, 6.9F, -0.3F);
      pose.mulPose(Axis.YP.rotation(-1.4F * (1 - n.s(0.6F, 1))));
      m.box(-0.1F, -0.7F, -0.3F, 0.75F, 0.7F, 0.3F, 1, Mech.DARK);
      m.lamp(0.2F, 0.6F, -0.16F, 0.6F, 0.82F, 0.16F, 0xFFFF3A30, n.s(0.9F, 1) * n.flick());
      end();
      slats(0.82F, 3.9F, 0.1F, 3, 1.1F, 0.5F);
      end();
   }

   /** Big and heavy. Shoulders swing out, the chamber turns between them, four claws clamp down before it lets go. */
   void plasma() {
      float rise = n.s(0.08F, 0.4F), out = n.s(0.25F, 0.65F), run = n.s(0.5F, 0.95F), kick = n.back()[0], clamp = Mth.clamp((n.charge() - 0.66F) / 0.3F, 0, 1);
      at(0, -kick * 0.3F, -1.4F - 1.5F * rise);
      m.box(-1.5F, 2.2F, -0.9F, 1.5F, 5, 1.3F, 0.95F, main);
      m.box(-1.1F, 1.7F, -1.3F, 1.1F, 4.4F, -0.8F, 0.75F, trim);
      for (int s = -1; s <= 1; s += 2) {                                   // armour on hinges
         at(s * 1.35F, 6.8F, 0.1F);
         pose.mulPose(Axis.ZP.rotation(s * -0.14F * out * (1 + n.vent())));
         pose.translate(s * (0.75F * out + 0.5F * n.show()) / 16, 0, 0);
         m.box(-0.35F, -2.4F, -1.1F, 0.35F, 2.6F, 1.1F, 0.8F, main);
         m.box(s * 0.3F - 0.15F, -1.6F, -0.6F, s * 0.3F + 0.15F, 1.6F, 0.6F, 0.9F, trim);
         m.lamp(s * 0.42F - 0.1F, -1.2F, -0.16F, s * 0.42F + 0.1F, 1.2F, 0.16F, n.glow(), n.lit(0));
         end();
      }
      // the chamber: a cage of four bars round a burning block
      at(0, 6.7F, 0);
      pose.mulPose(Axis.YP.rotation(n.spin()));
      float r = 0.7F + 0.35F * out;
      for (int i = 0; i < 4; i++) {
         pose.mulPose(Axis.YP.rotationDegrees(90));
         m.box(r - 0.16F, -1.7F, -0.22F, r + 0.2F, 1.7F, 0.22F, 1, Mech.STEEL);
      }
      float beat = (0.45F + 0.35F * n.charge()) * (1 + 0.08F * Mth.sin(time * (0.3F + n.charge())));
      m.lamp(-beat, -1.35F, -beat, beat, 1.35F, beat, n.glow(), n.lit(0.15F));
      m.lamp(-beat * 0.5F, -1.5F, -beat * 0.5F, beat * 0.5F, 1.5F, beat * 0.5F, 0xFFFFFFFF, n.charge());
      end();
      gather(6.7F, 4.2F, 12);
      // three barrel sections, one inside the other, sliding out and back
      at(0, -kick, 0);
      tube(8.4F, 9 + 1.3F * run, 1.35F, 1, Mech.DARK);
      tube(9 + 0.4F * run, 9.2F + 2.9F * run, 1.1F, 1, Mech.STEEL);
      tube(9.1F + 2.3F * run, 9.4F + 4 * run, 1.35F, 0.86F, main);
      glow(9 + 1.35F * run, 9 + 1.75F * run, 1.18F, n.lit(0) * run);
      glow(9.38F + 3.9F * run, 9.44F + 4.05F * run, 0.8F, n.lit(n.heat()) * run);
      for (int i = 0; i < 4; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(45 + i * 90));
         pose.translate(0, (10.2F + 2.4F * run) / 16, 1.5F / 16);
         pose.mulPose(Axis.XP.rotation(-0.75F * run * (1 - clamp)));
         m.box(-0.3F, -0.4F, -0.1F, 0.3F, 2 * run, 0.28F, 0.6F, trim);
         m.lamp(-0.12F, 0.3F, -0.2F, 0.12F, 1.5F * run, 0, n.glow(), clamp);
         pose.popPose();
      }
      halo(14.4F, 1.5F - 0.5F * clamp, 8, 0.3F, -n.spin() * 2, n.charge() * 0.8F * run);
      star(14.3F, 0.75F);
      end();
      slats(1.55F, 2.9F, 0.2F, 2, 1, 0.8F);
      end();
   }

   /** Two stubby barrels, one over the other, that take turns, fed by a drum that never stops. */
   void rapid() {
      float rise = n.s(0.1F, 0.45F), run = n.s(0.4F, 0.8F);
      at(0, 0, -1.3F - 0.9F * rise);
      m.box(-1, 2.8F, -0.9F, 1, 7.6F, 1, 0.92F, main);
      m.box(-0.6F, 7.2F, -1.2F, 0.6F, 8.8F, 1, 0.9F, Mech.DARK);
      for (int i = 0; i < 2; i++) {
         float z = i == 0 ? -0.75F : 0.5F;
         at(0, -n.back()[i], z);
         tube(8.2F, 9 + 2.5F * run, 0.5F, 1, BRIGHT);
         tube(9 + 1.5F * run, 9.3F + 2.5F * run, 0.66F, 0.9F, trim);
         glow(9.25F + 2.5F * run, 9.42F + 2.5F * run, 0.3F, n.lit(0.2F) * (0.5F + Math.max(0, n.back()[i])) * run);
         star(9.8F + 2.5F * run, 0.3F * Mth.clamp(n.back()[i], 0, 1));
         end();
      }
      for (int s = -1; s <= 1; s += 2) {
         at(s * 1.25F, 5.1F, -0.1F);                                       // the drums, one each side
         pose.mulPose(Axis.XP.rotation(n.spin() * 2.2F));
         pose.translate(s * 0.4F * n.show() / 16, 0, 0);
         m.box(-0.32F, -1, -1, 0.32F, 1, 1, 1, Mech.DARK);
         pose.mulPose(Axis.XP.rotationDegrees(45));
         m.box(-0.3F, -1, -1, 0.3F, 1, 1, 1, trim);
         m.lamp(s * 0.3F - 0.06F, -0.75F, -0.17F, s * 0.3F + 0.06F, 0.75F, 0.17F, n.glow(), n.lit(0.15F));
         m.lamp(s * 0.3F - 0.06F, -0.17F, -0.75F, s * 0.3F + 0.06F, 0.17F, 0.75F, n.glow(), n.lit(0.15F));
         end();
      }
      slats(0.68F, 7.5F, -0.2F, 2, 0.75F, 0.6F);
      end();
   }

   /** Three rings on a split barrel. They turn against each other until it is full, then move as one. */
   void particle() {
      float rise = n.s(0.06F, 0.35F), run = n.s(0.3F, 0.8F), fins = n.s(0.6F, 1), kick = n.back()[0], sync = Mth.clamp((n.charge() - 0.88F) / 0.12F, 0, 1);
      at(0, -kick * 0.25F, -1.4F - 1.7F * rise);
      m.box(-1.2F, 1.8F, -1, 1.2F, 5.8F, 1.3F, 0.9F, main);
      m.box(-0.7F, 1.4F, -1.5F, 0.7F, 4.8F, -0.9F, 0.7F, trim);
      m.lamp(-0.25F, 2, -1.62F, 0.25F, 4.3F, -1.45F, n.glow(), n.lit(0));
      at(0, -kick, 0);
      float split = 0.35F + 0.3F * n.charge() + 0.35F * n.show();
      for (int s = -1; s <= 1; s += 2) {                                   // a barrel in two halves with the beam's path between
         at(s * split * run, 0, 0);
         m.box(-0.42F, 5.6F, -0.6F, 0.42F, 7 + 6.8F * run, 0.6F, 0.8F, Mech.STEEL);
         m.lamp(-s * 0.34F - 0.1F, 6, -0.2F, -s * 0.34F + 0.1F, 6.6F + 6.4F * run, 0.2F, n.glow(), n.lit(0.1F) * run);
         end();
      }
      glow(6, 6.5F + 6.3F * run, 0.1F + 0.2F * n.charge(), n.charge() * run);
      for (int i = 0; i < 3; i++) {
         float way = i == 1 ? -1 : 1, turn = Mth.lerp(sync, n.spin() * (1 + 0.5F * i) * way, n.spin() * 2);
         hoop(7.3F + i * 2.3F * run, (1.5F + 0.2F * (2 - i)) * (0.75F + 0.25F * run), n.fine() ? 6 : 4, 0.5F, 0.3F, turn, i == 1 ? trim : main, n.lit(0) * (n.charge() * 3 > i ? 1 : 0.4F));
      }
      gather(13.8F, 5, 16);
      halo(14.3F, 1.7F - 0.7F * n.charge(), 10, 0.22F, n.spin() * 3, n.charge() * run);
      star(14.3F, 0.55F);
      end();
      for (int s = -1; s <= 1; s += 2) {                                   // braces down onto the forearm
         at(s * 1.25F, 4.6F, 0.6F);
         pose.mulPose(Axis.ZP.rotation(s * -0.55F * fins));
         pose.mulPose(Axis.XP.rotation(0.3F * fins));
         m.box(-0.18F, -0.2F, -0.45F, 0.18F, 3.2F * fins, 0.45F, 0.55F, trim);
         m.box(-0.1F, 2.6F * fins, -0.25F, 0.1F, 3.9F * fins, 0.25F, 0.5F, BRIGHT);
         end();
      }
      slats(1.28F, 2.7F, 0.1F, 3, 1, 0.75F);
      end();
   }

   /** Three barrels in a triangle on a carrier that clicks round one step for every shot. */
   void burst() {
      float rise = n.s(0.1F, 0.4F), run = n.s(0.35F, 0.8F), fan = n.s(0.6F, 1);
      at(0, 0, -1.5F - 1.2F * rise);
      m.box(-1.05F, 2.6F, -0.9F, 1.05F, 7, 1.1F, 0.9F, main);
      m.box(-0.35F, 3.1F, -1.25F, 0.35F, 6.2F, -0.8F, 0.8F, Mech.DARK);
      for (int i = 0; i < 3; i++) {                                        // one lamp for every shot it has ready
         m.lamp(-0.18F, 3.4F + i * 0.95F, -1.36F, 0.18F, 4.05F + i * 0.95F, -1.2F, n.glow(), n.lit(0) * (n.charge() * 3 > i || n.charge() < 0.05F ? 1 : 0.25F));
      }
      tube(6.8F, 7.9F, 1.15F, 1, trim);
      tube(7.8F, 8.6F + 0.4F * run, 0.5F, 1, Mech.DARK);
      for (int i = 0; i < 3; i++) {
         pose.pushPose();
         pose.mulPose(Axis.YP.rotation(i * Mth.TWO_PI / 3 + n.charge() * Mth.TWO_PI / 3 + n.show() * 2));
         pose.translate(0, -n.back()[i] / 16, (0.45F + 0.4F * fan) / 16);
         tube(7.7F, 8.6F + 3 * run, 0.44F, 1, BRIGHT);
         tube(8.6F + 2.2F * run, 8.9F + 3 * run, 0.56F, 0.85F, main);
         glow(8.85F + 3 * run, 9 + 3 * run, 0.26F, n.lit(0.1F) * run);
         star(9.3F + 3 * run, 0.28F + 0.3F * Mth.clamp(n.back()[i], 0, 1));
         pose.popPose();
      }
      hoop(8.5F + 1.2F * run, 1.05F + 0.35F * fan, 6, 0.42F, 0.22F, n.spin() * 0.5F, Mech.DARK, n.lit(0) * 0.7F);
      slats(1.12F, 3.5F, 0.15F, 3, 1, 0.6F);
      end();
   }

   /** Two long prongs that open like a tuning fork, and rings between them that line up before the beam starts. */
   void beam() {
      float rise = n.s(0.1F, 0.4F), run = n.s(0.35F, 0.8F), wide = n.s(0.55F, 1), kick = n.back()[0];
      at(0, -kick, -1.4F - 1.2F * rise);
      m.box(-1.1F, 2.6F, -0.9F, 1.1F, 7.4F, 1.1F, 0.85F, main);
      tube(7, 8.3F, 0.95F, 0.85F, Mech.DARK);
      glow(8.2F, 8.45F, 0.55F, n.lit(0.15F));
      for (int s = -1; s <= 1; s += 2) {
         at(s * (0.75F + 0.55F * wide), 6.6F, 0);
         pose.mulPose(Axis.ZP.rotation(s * (0.1F * wide - 0.17F * n.charge())));
         m.box(-0.3F, 0, -0.55F, 0.3F, 2 + 5.3F * run, 0.55F, 0.7F, trim);
         m.box(s * 0.25F - 0.15F, 0.4F, -0.3F, s * 0.25F + 0.15F, 1.6F + 3.4F * run, 0.3F, 0.8F, Mech.STEEL);
         m.lamp(-s * 0.26F - 0.08F, 1, -0.18F, -s * 0.26F + 0.08F, 1.6F + 4.9F * run, 0.18F, n.glow(), n.lit(0.1F) * run);
         end();
      }
      for (int i = 0; i < 3; i++) {                                        // tilted at rest, square to the beam when it fires
         at(0, 9 + i * 1.5F * run, 0);
         float tilt = (1 - n.charge()) * (0.5F + 0.3F * i);
         pose.mulPose(Axis.XP.rotation(tilt * Mth.sin(time * 0.05F + i * 2)));
         pose.mulPose(Axis.ZP.rotation(tilt * Mth.cos(time * 0.06F + i * 2) * 0.6F));
         float r = (0.95F - 0.13F * i) * (0.6F + 0.4F * wide);
         hoop(0, r, n.fine() ? 6 : 4, 0.34F, 0.16F, n.spin() * (i % 2 == 0 ? 2 : -2), BRIGHT, n.lit(0) * run);
         end();
      }
      glow(8.4F, 8.5F + 4.6F * run, 0.07F + 0.16F * n.charge(), n.charge() * run);
      gather(13.4F, 2.6F, 8);
      star(13.4F, 0.45F);
      end();
      at(0, 0, -1.4F - 1.2F * rise);
      slats(1.18F, 3.4F, 0.1F, 4, 0.95F, 0.65F);
      end();
   }

   // ── what they turn into ──

   /** Side panels part, the housing grows forward, three barrel sections run out, struts come down onto the arm, vents open, and a collar locks it. */
   void cannon() {
      float part = n.t(0, 0.25F), house = n.t(0.15F, 0.45F), run = n.t(0.35F, 0.78F), strut = n.t(0.6F, 0.85F), hole = n.t(0.72F, 0.92F), lock = n.t(0.9F, 1), kick = n.back()[0], full = n.charge();
      at(0, -kick * 0.25F, -1.6F - 1.5F * house);
      m.box(-1.3F, 1.4F, -1.2F, 1.3F, 4.6F + 2.4F * house, 1.5F, 0.96F, main);
      m.box(-0.8F, 1, -1.7F, 0.8F, 3.6F + 2 * house, -1.1F, 0.8F, trim);
      m.lamp(-0.22F, 1.6F, -1.84F, 0.22F, 1.6F + (1.6F + 1.8F * house) * Math.max(0.15F, full), -1.66F, n.glow(), lit(0.1F));
      for (int s = -1; s <= 1; s += 2) {
         at(s * (1.35F + 0.95F * part), 4.4F + 1.2F * house, 0);           // the panels stand off on two short arms
         pose.mulPose(Axis.YP.rotation(s * (0.35F * part + 0.5F * n.vent())));
         m.box(-0.3F, -3, -1.3F, 0.3F, 3, 1.3F, 0.82F, main);
         m.box(s * 0.28F - 0.14F, -2.2F, -0.7F, s * 0.28F + 0.14F, 2.2F, 0.7F, 0.9F, trim);
         m.lamp(s * 0.42F - 0.08F, -1.7F, -0.14F, s * 0.42F + 0.08F, 1.7F, 0.14F, n.glow(), lit(0));
         m.box(-s * 0.3F - 0.5F, -1.9F, -0.2F, -s * 0.3F + 0.5F, -1.4F, 0.2F, 1, Mech.STEEL);
         m.box(-s * 0.3F - 0.5F, 1.4F, -0.2F, -s * 0.3F + 0.5F, 1.9F, 0.2F, 1, Mech.STEEL);
         end();
         at(s * 1.25F, 3.4F, 1.1F);                                        // struts onto the forearm
         pose.mulPose(Axis.ZP.rotation(s * -0.5F * strut));
         m.box(-0.22F, 0, -0.4F, 0.22F, 3 * strut, 0.4F, 0.6F, trim);
         m.box(-0.34F, 2.6F * strut, -0.6F, 0.34F, 3.2F * strut, 0.6F, 0.8F, Mech.DARK);
         end();
      }
      at(0, -kick, 0);
      tube(6.4F, 7.2F + 1.7F * run, 1.75F, 1, Mech.DARK);
      tube(7 + 0.8F * run, 7.4F + 4.1F * run, 1.45F, 1, Mech.STEEL);
      tube(7.2F + 3.6F * run, 7.6F + 6.4F * run, 1.2F, 1, BRIGHT);
      tube(7.3F + 5.5F * run, 7.9F + 7.4F * run, 1.65F, 0.9F, main);
      glow(7.85F + 7.3F * run, 7.95F + 7.5F * run, 1.0F, lit(n.heat()) * run);
      // the rings turn against each other as it opens and as it fills, and go round together once it is full
      float same = Mth.clamp((full - 0.88F) / 0.12F, 0, 1);
      for (int i = 0; i < 3; i++) {
         float way = i == 1 ? -1 : 1;
         hoop(7.9F + i * 1.95F * run, 2.15F - 0.12F * i, n.fine() ? 8 : 4, 0.5F, 0.26F, Mth.lerp(same, (n.spin() * (1 + 0.4F * i) + n.turn() * 7) * way, n.spin() * 2), i == 1 ? trim : Mech.DARK, lit(0) * run * (full * 3 > i ? 1 : 0.4F));
      }
      for (int i = 0; i < 4; i++) {                                        // slots in the last section
         pose.pushPose();
         pose.mulPose(Axis.YP.rotationDegrees(45 + i * 90));
         pose.translate(0, (7.6F + 6.6F * run) / 16, 1.55F / 16);
         pose.mulPose(Axis.XP.rotation(-0.55F * hole * (1 - same * 0.7F)));
         m.box(-0.45F, -0.9F, -0.1F, 0.45F, 0.9F, 0.2F, 0.8F, trim);
         m.lamp(-0.3F, -0.7F, -0.22F, 0.3F, 0.7F, -0.08F, n.glow(), hole * (0.35F + full) * n.flick());
         pose.popPose();
      }
      halo(7.5F + 7.6F * run, 1.95F - 0.35F * lock, 6, 0.34F, 0.3F, lock * lit(0));
      gather(15.8F, 5.5F, 18);
      star(15.8F, 0.95F);
      end();
      slats(1.5F, 2, 0.1F, 3, 1, 0.9F);
      end();
   }

   /** The housing splits along its length, two rails run out past the fist, emitters turn in at the end, and the edge burns up from them. */
   void blade(int arm) {
      boolean twin = n.made().gun() == Gun.TWIN;
      float late = arm * 0.14F, part = n.t(late, 0.25F + late), rail = n.t(0.15F + late, 0.5F + late), look = n.t(0.42F + late, 0.62F + late), grow = n.t(0.58F + late, Math.min(1, 0.95F + late)), full = n.charge();
      if (part <= 0) {
         return;
      }
      at(0, 0, -1.3F);
      m.box(-0.5F, 3, -0.5F, 0.5F, 8, 0.9F, 0.9F, Mech.DARK);
      m.lamp(-0.2F, 3.6F, -0.62F, 0.2F, 7.4F, -0.46F, n.glow(), lit(0.1F) * part);
      for (int s = -1; s <= 1; s += 2) {
         at(s * (0.45F + 0.65F * part), 0, -0.1F);
         m.box(-0.34F, 2.8F, -0.75F, 0.34F, 8 + 1.2F * rail, 0.8F, 0.85F, s < 0 ? main : trim);
         m.box(-0.18F, 7 + 1.5F * rail, -0.35F, 0.18F, 8.2F + 4.6F * rail, 0.35F, 0.8F, BRIGHT);
         at(0, 8.3F + 4.5F * rail, 0);
         pose.mulPose(Axis.ZP.rotation(s * 1.5F * (1 - look)));            // the emitters swing in to face each other
         m.box(-0.34F, -0.5F, -0.45F, 0.34F, 0.9F, 0.45F, 0.7F, trim);
         m.lamp(-s * 0.3F - 0.12F, -0.2F, -0.2F, -s * 0.3F + 0.12F, 0.6F, 0.2F, n.glow(), look * lit(0.3F));
         end();
         end();
      }
      if (grow > 0) {
         // wide at the root, a point at the end; with little left in the core it gutters
         float long_ = (twin ? 11.5F : 15 + 1.5F * full) * grow, thick = (twin ? 0.8F : 1) * (1 + 0.3F * full), wild = n.weak() ? 0.35F : 0.05F;
         int cuts = n.fine() ? 9 : 5;
         for (int i = 0; i < cuts; i++) {
            float a = i / (float)cuts, b = (i + 1) / (float)cuts, w = thick * (0.85F - 0.55F * a) * (i == cuts - 1 ? 0.55F : 1) * (1 + wild * Mth.sin(time * 1.7F + i * 2.1F)), x = wild * 0.5F * Mth.sin(time * 2.3F + i * 1.3F);
            if (n.weak() && Mth.frac(Mth.sin(i * 7.7F + Mth.floor(time * 0.5F)) * 437.5F) < 0.18F) {
               continue;
            }
            m.lamp(x - w, 12.2F + long_ * a, -0.14F, x + w, 12.2F + long_ * b + 0.02F, 0.14F, n.glow(), 0.95F * n.flick());
            m.lamp(x - w * 0.42F, 12.2F + long_ * a, -0.22F, x + w * 0.42F, 12.2F + long_ * b + 0.02F, 0.22F, 0xFFFFFFFF, n.flick());
         }
         if (full > 0.05F) {                                                // a full guard: light runs up the edge and hangs round the point
            for (int i = 0; i < 4; i++) {
               float a = Mth.frac(time * 0.09F + i * 0.25F);
               m.lamp(-1.15F * thick * (1 - 0.55F * a), 12.2F + long_ * a, -0.3F, 1.15F * thick * (1 - 0.55F * a), 12.55F + long_ * a, 0.3F, 0xFFFFFFFF, full * Mth.sin(a * Mth.PI));
            }
            halo(12.2F + long_ * 0.86F, 1.7F - 0.5F * full, 6, 0.3F, time * 0.3F, full);
            halo(12.9F, 1.9F - 0.4F * full, 6, 0.34F, -time * 0.25F, full);
         }
      }
      end();
   }

   /** The other arm's shield: a hub, four struts that push out of it, and six panes of light that close into a rim. */
   void shield(float size) {
      float hub = n.t(0.3F, 0.5F), run = n.t(0.42F, 0.68F), pane = n.t(0.62F, 0.96F), hit = Mth.clamp(n.back()[1], 0, 1), full = n.charge();
      if (hub <= 0) {
         return;
      }
      at(0, 6.4F, -1.4F - 0.8F * hub);
      pose.scale(size, size, size);
      pose.pushPose();
      pose.scale(hub, hub, 1);
      m.box(-1.5F, -1.5F, -0.6F, 1.5F, 1.5F, 0.9F, 0.85F, main);
      pose.mulPose(Axis.ZP.rotation(Mth.PI / 4 + n.spin() * 0.3F));
      m.box(-1.15F, -1.15F, -0.95F, 1.15F, 1.15F, -0.3F, 0.9F, trim);
      m.lamp(-0.5F, -0.5F, -1.1F, 0.5F, 0.5F, -0.85F, n.glow(), lit(0.3F) * hub);
      pose.popPose();
      for (int i = 0; i < 6; i++) {
         pose.pushPose();
         pose.mulPose(Axis.ZP.rotation(i * Mth.TWO_PI / 6));
         if (i % 3 != 0) {
            m.box(-0.3F, 1, -0.45F, 0.3F, 1.4F + 5.4F * run, 0.15F, 0.7F, i % 2 == 0 ? trim : BRIGHT);
            m.lamp(-0.12F, 1.6F, -0.56F, 0.12F, 1.4F + 5 * run, -0.4F, n.glow(), lit(0.1F) * run);
         }
         float mine = Mth.clamp(pane * 2.2F - i * 0.2F, 0, 1), blink = n.weak() && Mth.frac(Mth.sin(i * 5.1F + Mth.floor(time * 0.4F)) * 437.5F) < 0.3F ? 0.2F : 1;
         if (mine > 0) {
            int bands = n.fine() ? 5 : 3;
            for (int k = 0; k < bands; k++) {                              // each pane a little see-through, brightest at the rim
               float y0 = Mth.lerp(k / (float)bands, 1.6F, 6.9F * mine), y1 = Mth.lerp((k + 0.86F) / bands, 1.6F, 6.9F * mine), w = y0 * 0.55F, wave = 0.5F + 0.5F * Mth.sin(time * 0.15F - k * 1.1F);
               m.lamp(-w, y0, -0.12F, w, y1, -0.02F, n.glow(), blink * (0.13F + 0.05F * k + 0.08F * wave + 0.5F * hit + 0.15F * full));
            }
            m.lamp(-3.9F * mine, 6.9F * mine, -0.3F, 3.9F * mine, 7.3F * mine, 0.14F, n.glow(), blink * (0.75F + 0.25F * full));
            m.lamp(-3.5F * mine, 7.02F * mine, -0.36F, 3.5F * mine, 7.18F * mine, 0.2F, 0xFFFFFFFF, blink * (0.5F + 0.5F * Math.max(hit, full)));
         }
         pose.popPose();
      }
      end();
   }

   /** Two limbs swing out to the sides, a string of light between their ends, and the arrow lies along the arm. */
   void bow() {
      float house = n.t(0, 0.3F), out = n.t(0.2F, 0.6F), bend = n.t(0.5F, 0.8F), string = n.t(0.75F, 1), full = n.charge(), kick = n.back()[0];
      at(0, 0, -1.5F - 1.1F * house);
      m.box(-0.95F, 3, -0.7F, 0.95F, 9.2F, 1, 0.9F, main);
      m.box(-0.55F, 3.6F, -1.05F, 0.55F, 8.4F, -0.6F, 0.85F, trim);
      for (int i = 0; i < 4; i++) {
         m.lamp(-0.18F, 4 + i * 1.05F, -1.18F, 0.18F, 4.7F + i * 1.05F, -1, n.glow(), lit(0) * (full * 4 > i ? 1 : 0.35F));
      }
      float pull = full * 4.6F * string, nock = 7.2F - pull, a = -1.5F * (1 - out) - 0.12F - 0.1F * full + 0.1F * kick, b = a - (0.5F + 0.32F * full - 0.3F * kick) * bend, one = 3.9F, two = 4.1F;
      for (int s = -1; s <= 1; s += 2) {
         at(s * 0.8F, 9, 0);
         m.box(-0.5F, -0.6F, -0.55F, 0.5F, 0.6F, 0.55F, 1, Mech.DARK);
         pose.pushPose();
         pose.mulPose(Axis.ZP.rotation(s * a));
         m.box(s > 0 ? 0 : -one, -0.5F, -0.42F, s > 0 ? one : 0, 0.5F, 0.42F, 0.85F, main);
         m.lamp(s > 0 ? 0.5F : -one + 0.3F, 0.4F, -0.2F, s > 0 ? one - 0.3F : -0.5F, 0.58F, 0.2F, n.glow(), lit(0.1F) * out);
         pose.popPose();
         pose.translate(s * Mth.cos(a) * one / 16, Mth.sin(a) * one / 16, 0);
         pose.pushPose();
         pose.mulPose(Axis.ZP.rotation(s * b));
         m.box(s > 0 ? -0.2F : -two, -0.34F, -0.3F, s > 0 ? two : 0.2F, 0.34F, 0.3F, 0.7F, BRIGHT);
         m.lamp(s > 0 ? two - 0.7F : -two, -0.42F, -0.38F, s > 0 ? two : -two + 0.7F, 0.42F, 0.38F, n.glow(), lit(0.2F) * bend);
         pose.popPose();
         end();
         if (string > 0) {
            float x = 0.8F + Mth.cos(a) * one + Mth.cos(b) * two, y = 9 + Mth.sin(a) * one + Mth.sin(b) * two, dx = -x * s, dy = nock - y, long_ = Mth.sqrt(x * x + dy * dy) * string, hum = Math.abs(kick) * 0.35F * Mth.sin(time * 5);
            at(s * x, y + hum, 0);
            pose.mulPose(Axis.ZP.rotation((float)Mth.atan2(-dx, dy)));
            m.lamp(-0.09F, 0, -0.09F, 0.09F, long_, 0.09F, n.glow(), lit(0.35F));
            end();
         }
      }
      if (string > 0 && full > 0.04F) {
         float tip = 13.2F + 1.2F * full;
         m.lamp(-0.2F, nock, -0.2F, 0.2F, tip, 0.2F, n.glow(), full * n.flick());
         m.lamp(-0.1F, nock, -0.1F, 0.1F, tip + 0.4F, 0.1F, 0xFFFFFFFF, full);
         for (int s = -1; s <= 1; s += 2) {                                 // the head, and two feathers
            at(0, tip, 0);
            pose.mulPose(Axis.ZP.rotation(s * 2.6F));
            m.lamp(-0.16F, 0, -0.16F, 0.16F, 1.7F, 0.16F, n.glow(), full);
            end();
            at(0, nock + 0.6F, 0);
            pose.mulPose(Axis.ZP.rotation(s * 2.5F));
            m.lamp(-0.12F, 0, -0.12F, 0.12F, 1.2F, 0.12F, n.glow(), full * 0.8F);
            end();
         }
      }
      gather(nock, 3.5F, 10);
      star(13.6F, 0.4F);
      end();
      slats(0.95F, 3.8F, 0.2F, 2, 1, 0.6F);
   }

   /** One of a pair. On the blaster's own arm the housing splits and swings open; on the other arm the second half unfolds. */
   void dual(int arm) {
      float part = arm == 0 ? n.t(0, 0.3F) : n.t(0.35F, 0.6F), run = arm == 0 ? n.t(0.35F, 0.75F) : n.t(0.55F, 0.92F), on = arm == 0 ? n.t(0.7F, 0.85F) : n.t(0.88F, 1), kick = n.back()[arm];
      if (part <= 0) {
         return;
      }
      at(0, 0, -1.3F - 0.7F * part);
      float swing = Mth.sin(part * Mth.PI) * 0.9F * (arm == 0 ? 1 : -1);
      pose.mulPose(Axis.YP.rotation(swing));
      m.box(-0.8F, 3.2F, -0.8F, 0.8F, 7.6F, 0.9F, 0.92F, main);
      m.box(-0.5F, 3.8F, -1.15F, 0.5F, 6.6F, -0.7F, 0.8F, trim);
      m.lamp(-0.16F, 4.1F, -1.26F, 0.16F, 6.2F, -1.1F, n.glow(), lit(0) * on);
      for (int s = -1; s <= 1; s += 2) {                                   // a fin each side that turns down into place
         at(s * 0.95F, 5.2F, 0);
         pose.mulPose(Axis.XP.rotation(1.6F * (1 - run) + 0.35F * n.vent()));
         m.box(-0.15F, -1.5F, -0.75F, 0.15F, 1.9F, 0.75F, 0.5F, trim);
         end();
      }
      at(0, -kick, 0);
      tube(7.3F, 8 + 1.6F * run, 0.75F, 1, Mech.DARK);
      tube(7.6F + 0.9F * run, 8.1F + 3.9F * run, 0.5F, 1, BRIGHT);
      tube(8 + 2.9F * run, 8.3F + 4.1F * run, 0.72F, 0.88F, main);
      glow(8.25F + 4 * run, 8.35F + 4.2F * run, 0.36F, lit(0.1F) * on);
      hoop(8.2F + 1.9F * run, 0.95F, 4, 0.3F, 0.2F, n.spin() * (arm == 0 ? 1 : -1), Mech.DARK, lit(0) * on);
      star(12.7F, 0.25F + 0.45F * Mth.clamp(kick, 0, 1));
      end();
      end();
   }

   /** Six barrels that unfold out of a stack one after another and line up round an axle. */
   void barrels() {
      float house = n.t(0, 0.3F), run = n.t(0.4F, 0.8F), lock = n.t(0.85F, 1), kick = n.back()[0];
      at(0, 0, -1.5F - 1.5F * house);
      m.box(-1.25F, 1.8F, -1.1F, 1.25F, 6, 1.4F, 0.95F, main);
      m.box(-0.7F, 1.4F, -1.55F, 0.7F, 5, -1, 0.8F, trim);
      m.lamp(-0.5F, 2, -1.68F, 0.5F, 2.4F, -1.5F, 0xFFFF6A20, n.heat() * n.flick());
      for (int s = -1; s <= 1; s += 2) {                                   // the feed, one belt a side
         at(s * 1.55F, 4, 0.1F);
         m.box(-0.3F, -1.8F, -0.8F, 0.3F, 1.8F, 0.8F, 0.9F, Mech.DARK);
         for (int i = 0; i < 3; i++) {
            float y = -1.3F + Mth.frac(i / 3F + n.spin() * 0.25F) * 2.6F;
            m.lamp(s * 0.32F - 0.06F, y - 0.25F, -0.55F, s * 0.32F + 0.06F, y + 0.25F, 0.55F, n.glow(), lit(0) * house);
         }
         end();
      }
      at(0, -kick, 0);
      tube(5.8F, 6.9F, 1.45F, 1, trim);
      pose.mulPose(Axis.YP.rotation(n.spin() * 1.8F + lock * Mth.HALF_PI));
      tube(6.6F, 7 + 5.6F * run, 0.35F, 1, Mech.DARK);
      for (int i = 0; i < 6; i++) {
         float mine = Mth.clamp(n.t(0.3F, 0.85F) * 3.2F - i * 0.4F, 0, 1);      // each finds its own place round the axle
         pose.pushPose();
         pose.mulPose(Axis.YP.rotation(i * Mth.TWO_PI / 6 * mine));
         pose.translate(0, 0, (0.45F + 0.55F * mine) / 16);
         tube(6.8F, 7.1F + 6 * run * Math.max(0.3F, mine), 0.33F, 1, i % 2 == 0 ? BRIGHT : Mech.STEEL);
         glow(7 + 6 * run * Math.max(0.3F, mine), 7.15F + 6 * run * Math.max(0.3F, mine), 0.2F, run * n.flick() * (0.3F + n.heat() + Mth.clamp(kick, 0, 1)));
         pose.popPose();
      }
      hoop(8.6F + 0.6F * run, 1.32F, 6, 0.42F, 0.2F, 0, Mech.DARK, lit(0) * run * 0.6F);
      hoop(8.9F + 3 * run, 1.32F, 6, 0.42F, 0.2F, 0, trim, lit(0) * run * 0.8F);
      star(13.6F, 0.3F + 0.4F * Mth.clamp(kick, 0, 1));
      end();
      slats(1.4F, 2.4F, 0.3F, 3, 1, 0.8F);
      end();
   }

   /** All of it has gone: an open case, its lamps blinking in turn. */
   void empty() {
      float open = n.t(0, 0.4F);
      for (int i = 0; i < 3; i++) {
         m.lamp(-0.5F + i * 0.4F, 5, -0.9F, -0.3F + i * 0.4F, 6, -0.7F, n.glow(), open * (0.3F + 0.7F * Math.max(0, Mth.sin(time * 0.15F - i * 1.1F))) * n.flick());
      }
   }

   /** One of the three guns that hover: chamber, barrel, a stabiliser each side and a ring that never touches it. Middle at y = 0, muzzle along y. */
   void hover(int which, float on) {
      float kick = n.back()[which], spread = 0.6F + 0.4F * on;
      at(0, -kick, 0);
      m.box(-0.8F, -3, -0.8F, 0.8F, 0.6F, 0.8F, 0.85F, main);
      m.box(-0.5F, -3.6F, -0.5F, 0.5F, -2.8F, 0.5F, 0.6F, Mech.DARK);
      tube(0.4F, 1.4F, 0.72F, 1, Mech.DARK);
      tube(1.2F, 1.4F + 3.2F * on, 0.45F, 1, BRIGHT);
      tube(0.8F + 2.9F * on, 1.5F + 3.3F * on, 0.62F, 0.9F, trim);
      glow(1.45F + 3.2F * on, 1.6F + 3.3F * on, 0.34F, lit(0.2F) + Mth.clamp(kick, 0, 1));
      pose.pushPose();
      pose.mulPose(Axis.YP.rotation(n.spin()));
      m.lamp(-0.9F, -2.1F, -0.3F, 0.9F, -0.7F, 0.3F, n.glow(), lit(0.2F));
      pose.popPose();
      end();
      for (int s = -1; s <= 1; s += 2) {
         at(s * 1.9F * spread, -1.4F - kick * 0.4F, 0);
         pose.mulPose(Axis.YP.rotation(0.25F * Mth.sin(time * 0.09F + which)));
         m.box(-0.2F, -2.2F, -0.9F, 0.2F, 1.9F, 0.9F, 0.55F, s < 0 ? main : trim);
         m.lamp(-s * 0.2F - 0.06F, -1.2F, -0.2F, -s * 0.2F + 0.06F, 0.9F, 0.2F, n.glow(), lit(0));
         end();
      }
      hoop(2.2F * on, 1.9F * spread, n.fine() ? 8 : 4, 0.34F, 0.16F, -n.spin() * 1.5F - time * 0.05F, Mech.DARK, lit(0.1F));
   }

   private float lit(float more) {
      return n.flick() * Mth.clamp(0.4F + 0.6F * n.charge() + more, 0, 1.25F);
   }
}
