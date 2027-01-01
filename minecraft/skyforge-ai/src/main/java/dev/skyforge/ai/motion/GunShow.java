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
      int t = at++ % ROUND;
      boolean firing = t >= 34 && t < (gun.steady() ? 96 : 78);
      it.step(gun, firing, (t - 34) / 32F, gun != Gun.PALM && t < 168);
      if (gun.steady() ? firing && t > 42 && t % (gun == Gun.RAPID ? 3 : 1) == 0 : gun == Gun.BURST ? t == 78 || t == 81 || t == 84 : t == 78) {
         it.fired(gun, 3);
      }
   }

   public String doing() {
      return switch (it.state) {
         case STORED -> "Folded";
         case DEPLOYING -> "Unfolding";
         case CHARGING -> it.gun.steady() ? "Firing" : "Charging";
         case FULL -> it.gun.steady() ? "Firing" : "Full";
         case FIRING -> "Firing";
         case COOLING -> "Cooling";
         case RETRACTING, TRANSFORMING -> "Folding";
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
         it.draw(new Mech(pose, buffers, 0xF000F0, round == 1), pose, paint, partial, time, 0);
         buffers.endBatch();
      }
      pose.popPose();
      Lighting.setupFor3DItems();
   }
}
