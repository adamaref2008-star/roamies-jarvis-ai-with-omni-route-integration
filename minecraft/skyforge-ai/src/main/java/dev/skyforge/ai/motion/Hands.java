package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.net.PosePayload;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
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
      if (a > 0.02F) {
         // bring the palm up to the middle and hold it there, shaking as it charges
         float hum = state == null ? 0 : state.charge() / 30F * 0.008F;
         pose.translate(s * -0.1F * a + Mth.sin(time * 2.7F) * hum, 0.13F * a + Mth.cos(time * 3.3F) * hum, -0.06F * a);
         float full = state == null ? 0 : Math.min(1, state.charge() / 30F);
         pose.translate(0, -0.02F * full, 0.09F * full * a);      // drawn back like a bow
         turn(pose, 9 * a - 3 * full, 0, s * 7 * full * a);
      }
      if (Math.abs(k) > 0.01F) {
         float snap = Math.min(1.7F, k);
         pose.translate(0, 0.07F * snap, 0.24F * snap);
         turn(pose, 20 * snap, 0, s * -6 * snap);
      }
      float block = Mth.lerp(partial, m.guardOld, m.guard);
      if (block > 0.01F && m.form == dev.skyforge.ai.arms.Gun.WARD) {        // the shield does the work; the blade waits beside it
         pose.translate(s * 0.12F * block, -0.14F * block, 0.1F * block);
         turn(pose, 0, 0, s * -10 * block);
      } else if (block > 0.01F) {                // the blade laid across the view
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
      if (g > 0) {
         pose.translate(s * -0.16F * g, 0.14F * g, -0.08F * g);
         turn(pose, 6 * g, 0, s * 38 * g);
      }
      float r = m.bell(m.rocket, Motion.ROCKET, partial);
      if (r > 0) {
         pose.translate(0, -0.22F * r, 0.12F * r);
      }
      float f = m.bell(m.fold, Motion.FOLD, partial);
      if (f > 0 && m.grow == 0) {
         pose.translate(s * 0.08F * f, -0.12F * f, 0.05F * f);
         turn(pose, -10 * f, 0, s * -45 * f);
      }
      if (m.engage > 0) {                        // the arm lifts by itself and the wrist turns over
         float w = m.bell(m.engage, Motion.ENGAGE, partial);
         pose.translate(s * -0.12F * w, 0.16F * w, -0.05F * w);
         turn(pose, 8 * w, 0, s * 80 * w);
      }
      cuts(pose, m, partial, s, MINE);
   }

   /** What each arm does in each of the strikes: one of the four moves, or -1 for holding still beside it. */
   private static final int[] MINE = {0, 1, 2, 3, -1, -1, 0, -1, 4, 2}, OTHER = {-1, -1, -1, -1, 0, 1, 0, 5, -1, 2};

   private static void cuts(PoseStack pose, Motion m, float partial, int s, int[] which) {
      float t = m.cutAt(partial), h = Motion.hold(t);
      if (h <= 0) {
         return;
      }
      if (m.before >= 0 && t < 0.25F) {
         float k = t / 0.25F;
         one(pose, which[m.before], Motion.hold(m.beforeAt) * (1 - k), Motion.strike(m.beforeAt), s);
         h = k * k * (3 - 2 * k);
      }
      one(pose, which[m.cut], h, Motion.strike(t), s);
   }

   private static void one(PoseStack pose, int move, float h, float c, int s) {
      switch (move) {
         case 0 -> {
            pose.translate(s * Mth.lerp(c, 0.25F, -0.95F) * h, 0.16F * h, -0.2F * h);
            turn(pose, -8 * h, s * Mth.lerp(c, -30, 62) * h, s * Mth.lerp(c, -10, 28) * h);
         }
         case 1 -> {
            pose.translate(s * Mth.lerp(c, -0.85F, 0.2F) * h, Mth.lerp(c, -0.25F, 0.4F) * h, -0.2F * h);
            turn(pose, Mth.lerp(c, -20, 25) * h, s * Mth.lerp(c, 55, -20) * h, s * Mth.lerp(c, 30, -20) * h);
         }
         case 2 -> {
            pose.translate(s * -0.3F * h, Mth.lerp(c, 0.55F, -0.4F) * h, -0.22F * h);
            turn(pose, Mth.lerp(c, 48, -52) * h, 0, s * 8 * h);
         }
         case 3 -> {
            pose.translate(s * Mth.lerp(c, 0.1F, -0.42F) * h, Mth.lerp(c, -0.1F, 0.2F) * h, Mth.lerp(c, 0.35F, -0.6F) * h);
            turn(pose, Mth.lerp(c, 14, -4) * h, s * Mth.lerp(c, -12, 10) * h, s * Mth.lerp(c, 0, 70) * h);
         }
         case 4 -> {                             // wide and level, out of the view and back in
            pose.translate(s * Mth.lerp(c, 0.45F, -1.5F) * h, 0.2F * h, -0.25F * h);
            turn(pose, -6 * h, s * Mth.lerp(c, -45, 95) * h, s * Mth.lerp(c, -14, 34) * h);
         }
         case 5 -> {                             // the shield turned flat to the front and driven out
            pose.translate(s * Mth.lerp(c, -0.1F, -0.36F) * h, Mth.lerp(c, 0.18F, 0.32F) * h, Mth.lerp(c, 0.1F, -0.6F) * h);
            face(pose, s, h);
         }
         default -> {
            pose.translate(s * 0.12F * h, -0.08F * h, 0.08F * h);
         }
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

   /** Turns the shield round its own middle until its whole face is in view. */
   private static void face(PoseStack pose, int s, float much) {
      pose.translate(s * 0.55F, -0.45F, -0.9F);
      pose.mulPose(Axis.YP.rotationDegrees(s * 50 * much));
      pose.translate(s * -0.55F, 0.45F, 0.9F);
   }

   /** The other arm, when a second blaster is on it or it touches the helmet. Returns true if it was drawn, so the empty flying hand isn't drawn as well. */
   public static boolean other(RenderHandEvent e) {
      LocalPlayer p = Minecraft.getInstance().player;
      if (p == null || e.getHand() != InteractionHand.OFF_HAND || !SuitHelper.powered(p) || p.getMainArm() != HumanoidArm.RIGHT || !p.getOffhandItem().isEmpty()) {
         return false;
      }
      Motion m = Motion.of(p);
      float partial = e.getPartialTick(), touch = Math.min(1, m.bell(m.touch, Motion.TOUCH, partial) * 1.8F);
      Arsenal arms = Arsenal.of(p);
      float pair = arms.form != null && arms.form.paired() ? Mth.clamp((Mth.lerp(partial, arms.turnOld, arms.turn) - 0.25F) / 0.35F, 0, 1) : 0;
      if (pair <= 0 && (touch <= 0 || FlightController.flying(p))) {
         return false;
      }
      PoseStack pose = e.getPoseStack();
      pose.pushPose();
      if (pair > 0 && arms.form.edged()) {       // the second blade, or the shield
         boolean shield = arms.form == dev.skyforge.ai.arms.Gun.WARD;
         float guard = Mth.lerp(partial, m.guardOld, m.guard), kick = Mth.clamp(Mth.lerp(partial, m.kickOld, m.kick), 0, 1.2F) * guard, sway = Mth.sin((p.tickCount + partial) * 0.08F) * 0.008F;
         pose.translate(0, -0.55F * (1 - pair) + sway, 0);
         if (shield) {
            pose.translate(0.2F * guard, 0.27F * guard, -0.2F * guard + 0.16F * kick);
            face(pose, -1, guard);
         } else {
            pose.translate(0.1F * guard, 0.16F * guard, -0.08F * guard + 0.1F * kick);
            turn(pose, 4 * guard, -46 * guard, -14 * guard);
         }
         cuts(pose, m, partial, -1, OTHER);
      } else if (pair > 0) {      // the second of the two blasters, with a kick of its own
         float aim = Mth.lerp(partial, m.pairOld, m.pair), back = Mth.lerp(partial, m.offKickOld, m.offKick);
         pose.translate(0.1F * aim, -0.5F * (1 - pair) + 0.13F * aim + 0.07F * back, -0.06F * aim + 0.24F * back);
         turn(pose, 9 * aim + 20 * back, 0, 6 * back);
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
