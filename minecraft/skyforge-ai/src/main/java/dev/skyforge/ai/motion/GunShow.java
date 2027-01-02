package dev.skyforge.ai.motion;

import com.mojang.blaze3d.platform.Lighting;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.arms.Gun;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.util.Mth;

/** One blaster on show in the suit's menu: it unfolds, charges, fires, cools and folds away, over and over. */
public final class GunShow {
   private static final int ROUND = 190;
   private final Arsenal it = new Arsenal();
   private int at;

   public void restart() {
      at = 0;
   }

   public void tick(Gun gun) {
      if (gun.form()) {
         form(gun);
         return;
      }
      int t = at++ % ROUND;
      boolean firing = t >= 34 && t < (gun.steady() ? 96 : 78);
      it.step(gun, null, firing, (t - 34) / 32F, gun != Gun.PALM && t < 168);
      if (gun.steady() ? firing && t > 42 && t % (gun == Gun.RAPID ? 3 : 1) == 0 : gun == Gun.BURST ? t == 78 || t == 81 || t == 84 : t == 78) {
         it.fired(gun, 3, 0);
      }
   }

   /** Unfolds as the blaster it is, turns, works for a while, and turns back. */
   private void form(Gun gun) {
      int t = at++ % 230;
      boolean firing = t >= 66 && t < (gun == Gun.CANNON || gun == Gun.BOW ? 100 : 130);
      it.ward = gun.edged() && t >= 100 && t < 160 ? Math.min(1, (t - 100) / 26F) : 0;
      it.step(from, t >= 22 && t < 176 ? gun : null, firing && !gun.edged(), (t - 66) / 30F, t < 212);
      boolean shot = switch (gun) {
         case CANNON, BOW -> t == 100;
         case DUAL -> firing && t % 5 == 0;
         case BARRELS -> firing && t > 78 && t % 2 == 0;
         case FLOAT -> firing && t % 4 == 0;
         default -> false;
      };
      if (shot) {
         it.fired(gun, 3, gun == Gun.DUAL ? t / 5 % 2 : gun == Gun.FLOAT ? t / 4 % 3 : 0);
      }
   }

   /** The parts to show it with. */
   public void made(int bits) {
      it.parts = bits;
      it.loose = true;                                                      // no arm in the picture, so nothing that goes round one
   }

   /** Which blaster it starts out as. */
   public Gun from = Gun.PALM;

   public String doing() {
      return switch (it.state) {
         case STORED -> "Folded";
         case DEPLOYING -> "Unfolding";
         case CHARGING -> it.acting().steady() ? "Firing" : "Charging";
         case FULL -> it.acting().steady() ? "Firing" : "Full";
         case FIRING -> "Firing";
         case COOLING -> "Cooling";
         case RETRACTING -> "Folding";
         case TRANSFORMING -> it.form == null ? "Folding" : "Transforming";
         default -> "Ready";
      };
   }

   public void draw(GuiGraphics g, LocalPlayer p, float cx, float cy, float size, float partial) {
      float time = at + partial;
      PoseStack pose = g.pose();
      g.flush();
      pose.pushPose();
      pose.translate(cx, cy, 180);
      pose.scale(size, size, size);
      pose.mulPose(Axis.XP.rotationDegrees(-24 + 9 * Mth.sin(time * 0.021F)));
      pose.mulPose(Axis.YP.rotationDegrees(22 * Mth.sin(time * 0.03F)));
      pose.mulPose(Axis.ZP.rotationDegrees(-90));                           // muzzle to the right
      pose.mulPose(Axis.YP.rotationDegrees(-62));                           // and its back towards us
      pose.translate(0, -0.48F, 0.1F);
      Lighting.setupForEntityInInventory();
      var buffers = Minecraft.getInstance().renderBuffers().bufferSource();
      Mech.Paint paint = Mech.paint(p);
      for (int round = 0; round < 2; round++) {
         Mech m = new Mech(pose, buffers, 0xF000F0, round == 1);
         it.draw(m, pose, paint, partial, time, 0, 0);
         if (it.form != null && it.form.paired()) {
            pose.pushPose();
            pose.translate(0, 0, 0.34F);
            if (it.form == Gun.WARD) {                                      // turned to us, or only its rim would show
               pose.translate(0, 0, 0.12F);
               pose.mulPose(Axis.YP.rotationDegrees(62));
            }
            it.draw(m, pose, paint, partial, time, 0, 1);
            pose.popPose();
         } else if (it.form == Gun.FLOAT) {
            Hover.show(m, it, paint, partial, time);
         }
         buffers.endBatch();
      }
      pose.popPose();
      Lighting.setupFor3DItems();
   }
}
