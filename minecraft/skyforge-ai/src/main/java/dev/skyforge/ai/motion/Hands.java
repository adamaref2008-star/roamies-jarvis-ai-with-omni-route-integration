package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.net.PosePayload;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.suit.NanoForm;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.renderer.entity.player.PlayerRenderer;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.HumanoidArm;
import net.minecraft.world.entity.player.Player;
import net.neoforged.neoforge.client.event.RenderHandEvent;

/** The same moves through the wearer's own eyes. */
public final class Hands {
   private Hands() {
   }

   /** Our cuts replace the game's own swing, so the two don't fight. */
   public static boolean cutting(Player p) {
      return SuitHelper.powered(p) && Motion.of(p).swing > 0;
   }

   /** Moves the main hand. x is right, y up, z towards the eye. */
   public static void move(PoseStack pose, Player p, InteractionHand hand, float partial) {
      if (hand != InteractionHand.MAIN_HAND || !SuitHelper.powered(p)) {
         return;
      }
      Motion m = Motion.of(p);
      int s = p.getMainArm() == HumanoidArm.RIGHT ? 1 : -1;
      PosePayload state = ClientState.POSES.get(p.getId());
      float time = p.tickCount + partial, k = Mth.lerp(partial, m.kickOld, m.kick), a = Mth.lerp(partial, m.aimOld, m.aim);
      if (a > 0.02F && m.form != NanoForm.SHIELD) {
         // bring the palm up to the middle and hold it there, shaking as it charges
         float hum = state == null ? 0 : state.charge() / 30F * 0.008F;
         pose.translate(s * -0.1F * a + Mth.sin(time * 2.7F) * hum, 0.13F * a + Mth.cos(time * 3.3F) * hum, -0.06F * a);
         float full = state == null ? 0 : Math.min(1, state.charge() / 30F);
         pose.translate(0, -0.02F * full, 0.09F * full * a);      // drawn back like a bow
         turn(pose, 9 * a - 3 * full, 0, s * 7 * full * a);
      }
      if (Math.abs(k) > 0.01F && m.form != NanoForm.SHIELD) {
         float snap = Math.min(1.7F, k);
         pose.translate(0, 0.07F * snap, 0.24F * snap);
         turn(pose, 20 * snap, 0, s * -6 * snap);
      }
      float block = Mth.lerp(partial, m.guardOld, m.guard);
      if (block > 0.01F) {                       // the blade laid across the view
         pose.translate(s * -0.1F * block, 0.16F * block, -0.08F * block);
         turn(pose, 4 * block, s * 46 * block, s * 14 * block);
      }
      float dress = Dress.watching(p, partial);
      if (dress > 0) {                           // up in front of you, turning over while the metal closes round it
         pose.translate(s * -0.16F * dress, 0.2F * dress, -0.06F * dress);
         turn(pose, 10 * dress, s * 8 * dress, s * (-30 + 55 * Mth.clamp((Loom.on(p, partial) - 8) / 24, 0, 1)) * dress);
      }
      float look = Arsenal.looking(p, partial);
      if (look > 0) {                            // brought up across the view and turned slowly, so its parts can be seen
         look = look * look * (3 - 2 * look);
         pose.translate(s * -0.2F * look, 0.24F * look, -0.1F * look);
         turn(pose, 12 * look, s * 12 * look, s * (-12 + 16 * Mth.sin(time * 0.11F)) * look);
      }
      float g = m.bell(m.grow, Motion.GROW, partial);
      if (g > 0 && m.form != NanoForm.PODS) {
         pose.translate(s * -0.16F * g, 0.14F * g, -0.08F * g);
         turn(pose, 6 * g, 0, s * 38 * g);
      }
      float r = m.bell(m.rocket, Motion.ROCKET, partial);
      if (r > 0) {
         pose.translate(0, -0.22F * r, 0.12F * r);
      }
      float f = m.bell(m.fold, Motion.FOLD, partial);
      if (f > 0 && m.grow == 0 && m.folding != NanoForm.SHIELD) {
         pose.translate(s * 0.08F * f, -0.12F * f, 0.05F * f);
         turn(pose, -10 * f, 0, s * -45 * f);
      }
      if (m.engage > 0) {                        // the arm lifts by itself and the wrist turns over
         float w = m.bell(m.engage, Motion.ENGAGE, partial);
         pose.translate(s * -0.12F * w, 0.16F * w, -0.05F * w);
         turn(pose, 8 * w, 0, s * 80 * w);
      }
      float t = m.cutAt(partial), h = Motion.hold(t), c = Motion.strike(t);
      if (h > 0) {
         switch (m.cut) {
            case 0 -> {
               pose.translate(s * Mth.lerp(c, 0.25F, -0.95F) * h, 0.16F * h, -0.2F * h);
               turn(pose, -8 * h, s * Mth.lerp(c, -30, 62) * h, s * Mth.lerp(c, -10, 28) * h);
            }
            case 1 -> {
               pose.translate(s * Mth.lerp(c, -0.85F, 0.2F) * h, Mth.lerp(c, -0.25F, 0.4F) * h, -0.2F * h);
               turn(pose, Mth.lerp(c, -20, 25) * h, s * Mth.lerp(c, 55, -20) * h, s * Mth.lerp(c, 30, -20) * h);
            }
            case 3 -> {
               pose.translate(s * Mth.lerp(c, 0.1F, -0.42F) * h, Mth.lerp(c, -0.1F, 0.2F) * h, Mth.lerp(c, 0.35F, -0.6F) * h);
               turn(pose, Mth.lerp(c, 14, -4) * h, s * Mth.lerp(c, -12, 10) * h, s * Mth.lerp(c, 0, 70) * h);
            }
            default -> {
               pose.translate(s * -0.3F * h, Mth.lerp(c, 0.55F, -0.4F) * h, -0.22F * h);
               turn(pose, Mth.lerp(c, 48, -52) * h, 0, s * 8 * h);
            }
         }
      }
      float up = Mth.lerp(partial, m.raiseOld, m.raise);
      if (m.form == NanoForm.SHIELD) {
         pose.translate(0, -0.25F * up, 0);
      }
   }

   private static void turn(PoseStack pose, float x, float y, float z) {
      // round the elbow, which sits below and behind the view
      pose.translate(0, -0.5F, 0.35F);
      pose.mulPose(Axis.YP.rotationDegrees(y));
      pose.mulPose(Axis.XP.rotationDegrees(x));
      pose.mulPose(Axis.ZP.rotationDegrees(z));
      pose.translate(0, 0.5F, -0.35F);
   }

   /** The shield arm. Returns true if it was drawn, so the empty flying hand isn't drawn as well. */
   public static boolean shield(RenderHandEvent e) {
      LocalPlayer p = Minecraft.getInstance().player;
      if (p == null || e.getHand() != InteractionHand.OFF_HAND || !SuitHelper.powered(p) || p.getMainArm() != HumanoidArm.RIGHT || !p.getOffhandItem().isEmpty()) {
         return false;
      }
      Motion m = Motion.of(p);
      float partial = e.getPartialTick(), up = Mth.lerp(partial, m.raiseOld, m.raise), touch = Math.min(1, m.bell(m.touch, Motion.TOUCH, partial) * 1.8F);
      Arsenal arms = Arsenal.of(p);
      float pair = arms.form == dev.skyforge.ai.arms.Gun.DUAL ? Mth.clamp((Mth.lerp(partial, arms.turnOld, arms.turn) - 0.25F) / 0.35F, 0, 1) : 0;
      if (up < 0.03F && pair <= 0 && (touch <= 0 || FlightController.flying(p))) {
         return false;
      }
      float k = Mth.lerp(partial, m.kickOld, m.kick), brace = Mth.clamp((up - 0.35F) / 0.65F, 0, 1);
      PoseStack pose = e.getPoseStack();
      pose.pushPose();
      if (up < 0.03F && pair > 0) {             // the second of the two blasters, with a kick of its own
         float aim = Mth.lerp(partial, m.pairOld, m.pair), back = Mth.lerp(partial, m.offKickOld, m.offKick);
         pose.translate(0.1F * aim, -0.5F * (1 - pair) + 0.13F * aim + 0.07F * back, -0.06F * aim + 0.24F * back);
         turn(pose, 9 * aim + 20 * back, 0, 6 * back);
      } else if (up >= 0.03F) {
         pose.translate(0.04F * up + 0.06F * brace, -0.55F * (1 - Math.min(1, up * 2.8F)) - 0.14F * brace, 0.14F * k - 0.05F * brace);
         turn(pose, 6 * k, -14 * brace, -24 * brace);
      } else {
         pose.translate(-0.1F, -0.5F * (1 - touch) + 0.1F * touch, 0.25F * touch);
         turn(pose, 24 * touch, 0, 12 * touch);
      }
      pose.translate(-0.64F, -0.6F, -0.72F);
      pose.mulPose(Axis.YP.rotationDegrees(-45));
      pose.translate(1, 3.6F, 3.5F);
      pose.mulPose(Axis.ZP.rotationDegrees(-120));
      pose.mulPose(Axis.XP.rotationDegrees(200));
      pose.mulPose(Axis.YP.rotationDegrees(135));
      pose.translate(-5.6F, 0, 0);
      if (Minecraft.getInstance().getEntityRenderDispatcher().getRenderer(p) instanceof PlayerRenderer r) {
         r.renderLeftHand(pose, e.getMultiBufferSource(), e.getPackedLight(), p);
      }
      pose.popPose();
      return true;
   }
}
