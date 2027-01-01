package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.arms.Gun;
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

   /** A little white star at the muzzle that swells with the charge. */
   private void star(float y, float size) {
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
}
