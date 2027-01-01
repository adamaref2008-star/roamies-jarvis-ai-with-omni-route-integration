package dev.skyforge.ai.motion;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.client.Draw;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.net.PosePayload;
import dev.skyforge.client.ClientState;
import dev.skyforge.suit.NanoForm;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.model.HumanoidModel;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.RenderLayerParent;
import net.minecraft.client.renderer.entity.layers.RenderLayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

/** Blade light, cuts, the shield wall and cannon charge, on anyone seen from outside. */
final class ArmLayer<T extends LivingEntity, M extends HumanoidModel<T>> extends RenderLayer<T, M> {
   ArmLayer(RenderLayerParent<T, M> parent) {
      super(parent);
   }

   @Override
   public void render(PoseStack pose, MultiBufferSource buffers, int light, T e, float limbSwing, float limbAmount, float partial, float age, float headYaw, float headPitch) {
      if (!(e instanceof Player) || e.isInvisible() || !SuitHelper.powered(e)) {
         return;
      }
      float out = Edges.out(e, partial);
      if (out > 0) {
         VertexConsumer lit = Gfx.energy(buffers);
         for (int side = -1; side <= 1; side += 2) {
            float x = side * 0.17F;
            on(pose, side < 0 ? getParentModel().rightArm : getParentModel().leftArm, () -> Edges.blade(lit, pose, new Vec3(x, 0.42, -0.06), new Vec3(0, 1, -0.12), out, age));
         }
      }
      Motion m = Motion.of(e);
      PosePayload state = ClientState.POSES.get(e.getId());
      float up = Mth.lerp(partial, m.raiseOld, m.raise);
      if (m.form == NanoForm.NONE && m.swing == 0 && up < 0.05F && m.fold == 0 && !m.auto && m.release == 0 && (state == null || !state.firing()) && !Arsenal.of(e).out()) {
         return;
      }
      plates(pose, buffers, light, m, state, e, partial, age);
      if (m.form == NanoForm.NONE && m.swing == 0 && up < 0.05F && m.fold == 0 && !m.auto && m.release == 0) {
         return;
      }
      VertexConsumer vc = Gfx.energy(buffers);
      int rgb = Motion.color(e);
      float grown = 1 - m.grow / (float)Motion.GROW, time = age;
      pilot(pose, vc, m, partial, time, rgb);
      float built = m.grow == 0 ? 0 : (Motion.GROW - m.grow + partial) / Motion.GROW, gone = m.fold == 0 ? 0 : (Motion.FOLD - m.fold + partial) / Motion.FOLD;
      if (built > 0) {
         assemble(pose, vc, m.form, built, time, rgb, 1);
      } else if (gone > 0) {
         assemble(pose, vc, m.folding, 1 - gone, time, rgb, 1 - gone);
      }
      if (m.form == NanoForm.BLADE) {
         on(pose, getParentModel().rightArm, () -> Shapes.edge(vc, pose, new Vec3(-0.125, 0.55, 0.02), new Vec3(-0.125, 0.55 + 0.85 * grown, 0.02), time, rgb, grown));
      } else if (m.form == NanoForm.MAUL) {
         on(pose, getParentModel().rightArm, () -> {
            pose.translate(-0.06, 1.02, 0);
            Draw.orb(vc, pose, 0.34F * grown, rgb, 0.22F + 0.08F * Mth.sin(time * 0.3F));
         });
      } else if (m.form == NanoForm.CANNON && state != null && state.firing()) {
         float charge = state.charge() / 30F;
         on(pose, getParentModel().rightArm, () -> {
            pose.translate(-0.06, 0.95, 0);
            pose.mulPose(com.mojang.math.Axis.XP.rotationDegrees(90));
            for (int i = 0; i < 3; i++) {
               float t = 1 - (time * 0.07F + i / 3F) % 1;
               Draw.ring(vc, pose, 0.12F + t * 0.4F, 0.15F + t * 0.4F, 18, time * 0.2F * (i % 2 == 0 ? 1 : -1), 0.8F, rgb, (1 - t) * (0.3F + charge * 0.7F));
            }
            Draw.orb(vc, pose, 0.1F + charge * 0.2F, 0xFFFFFF, 0.5F + charge * 0.5F);
         });
      }
      if (m.swing > 0) {
         pose.pushPose();
         pose.translate(0, m.cut == 2 ? 0.25F : 0.35F, 0);
         Shapes.cut(vc, pose, m.cut, m.cutAt(partial), rgb, m.form == NanoForm.MAUL ? 1.75F : 1.95F);
         pose.popPose();
      }
      if (up > 0.45F) {
         float open = Mth.clamp((up - 0.45F) / 0.5F, 0, 1);
         pose.pushPose();
         pose.translate(0, 0.45F, -1.0F);
         Shapes.barrier(vc, pose, open, m.ripple == 0 ? 0 : (m.ripple - partial) / 10F, time, rgb, 0.6F);
         pose.popPose();
      }
   }

   /** The same, in your own hands. */
   static void own(net.neoforged.neoforge.client.event.RenderArmEvent e) {
      Player p = e.getPlayer();
      PosePayload state = ClientState.POSES.get(p.getId());
      if (state == null || !SuitHelper.powered(p)) {
         return;
      }
      Motion m = Motion.of(p);
      float partial = net.minecraft.client.Minecraft.getInstance().getTimer().getGameTimeDeltaPartialTick(false), time = p.tickCount + partial;
      float built = m.grow == 0 ? 0 : (Motion.GROW - m.grow + partial) / Motion.GROW, t = built > 0 ? built : m.fold == 0 ? 0 : 1 - (Motion.FOLD - m.fold + partial) / Motion.FOLD, aim = Mth.lerp(partial, m.aimOld, m.aim);
      NanoForm what = built > 0 ? m.form : m.folding;
      boolean right = e.getArm() == net.minecraft.world.entity.HumanoidArm.RIGHT, gun = right != SuitHelper.leftHanded(p);
      Arsenal arms = Arsenal.of(p);
      boolean piece = gun ? arms.out() : arms.form == dev.skyforge.ai.arms.Gun.DUAL, blaster = gun && !piece && aim > 0.03F && (m.form == NanoForm.NONE || m.form == NanoForm.BLADE), work = right && m.auto && m.work != null, arm = t > 0 && right && what != NanoForm.SHIELD && what != NanoForm.PODS && what != NanoForm.NONE;
      if (!blaster && !work && !arm && !piece) {
         return;
      }
      PoseStack pose = e.getPoseStack();
      Mech.Paint paint = Mech.paint(p);
      pose.pushPose();
      pose.translate((right ? -6F : 6F) / 16, 2F / 16, 0);
      for (int round = 0; round < 2; round++) {
         Mech k = new Mech(pose, e.getMultiBufferSource(), e.getPackedLight(), round == 1);
         if (arm) {
            Nanites.sleeve(k, pose, paint, t, what == NanoForm.BLADE ? 23 : 17, 2.5F, time);
         }
         if (work) {
            Nanites.palm(k, pose, paint, time, 1);
         }
         if (piece) {
            arms.draw(k, pose, paint, partial, time, 0, gun ? 0 : 1);
         }
         if (blaster) {
            pose.pushPose();
            pose.translate(0, 11F / 16, 0);
            Nanites.petals(k, pose, paint, aim, Math.min(1, state.charge() / 30F), time);
            pose.popPose();
         }
      }
      pose.popPose();
   }

   /** Everything solid that moves on the arms while something is being made: two rounds, metal and light. */
   private void plates(PoseStack pose, MultiBufferSource buffers, int light, Motion m, PosePayload state, T e, float partial, float time) {
      float built = m.grow == 0 ? 0 : (Motion.GROW - m.grow + partial) / Motion.GROW, gone = m.fold == 0 ? 0 : 1 - (Motion.FOLD - m.fold + partial) / Motion.FOLD;
      NanoForm what = built > 0 ? m.form : m.folding;
      float t = built > 0 ? built : gone, aim = Mth.lerp(partial, m.aimOld, m.aim);
      Arsenal arms = Arsenal.of(e);
      boolean piece = arms.out(), blaster = !piece && aim > 0.03F && (m.form == NanoForm.NONE || m.form == NanoForm.BLADE) && state != null, work = m.auto && m.work != null;
      if (t <= 0 && !blaster && !work && !piece) {
         return;
      }
      var body = getParentModel();
      Mech.Paint paint = Mech.paint(e);
      boolean left = SuitHelper.leftHanded(e);
      for (int round = 0; round < 2; round++) {
         Mech k = new Mech(pose, buffers, light, round == 1);
         if (t > 0) {
            switch (what) {
               case SHIELD -> on(pose, body.leftArm, () -> {
                  pose.translate(3.4F / 16, 7F / 16, 0);
                  pose.mulPose(com.mojang.math.Axis.YP.rotationDegrees(-90));
                  Nanites.disc(k, pose, paint, t, 9);
               });
               case PODS -> on(pose, body.body, () -> {
                  for (int side = -1; side <= 1; side += 2) {
                     pose.pushPose();
                     pose.translate(side * 5.4F / 16, 1.5F / 16, 2.5F / 16);
                     pose.mulPose(com.mojang.math.Axis.ZP.rotationDegrees(180));
                     Nanites.sleeve(k, pose, paint, t, 9, 2.6F, time + side * 9);
                     pose.popPose();
                  }
               });
               case NONE -> {
               }
               default -> on(pose, body.rightArm, () -> {
                  pose.translate(-1F / 16, 0, 0);
                  Nanites.sleeve(k, pose, paint, t, what == NanoForm.BLADE ? 23 : 17, 2.5F, time);
               });
            }
         }
         if (piece) {
            on(pose, left ? body.leftArm : body.rightArm, () -> {
               pose.translate((left ? 1F : -1F) / 16, 0, 0);
               arms.draw(k, pose, paint, partial, time, left ? -1 : 1, 0);
            });
            if (arms.form == dev.skyforge.ai.arms.Gun.DUAL) {
               on(pose, left ? body.rightArm : body.leftArm, () -> {
                  pose.translate((left ? -1F : 1F) / 16, 0, 0);
                  arms.draw(k, pose, paint, partial, time, left ? 1 : -1, 1);
               });
            }
         }
         if (blaster) {
            on(pose, left ? body.leftArm : body.rightArm, () -> {
               pose.translate((left ? 1F : -1F) / 16, 11F / 16, 0);
               Nanites.petals(k, pose, paint, aim, Math.min(1, state.charge() / 30F), time);
            });
         }
         if (work) {
            on(pose, body.rightArm, () -> Nanites.palm(k, pose, paint, time, 1));
         }
      }
   }

   /** A weapon coming together, or apart: motes winding down the arm behind a bright ring, and a flash when it locks. */
   private void assemble(PoseStack pose, VertexConsumer vc, NanoForm what, float t, float time, int rgb, float alpha) {
      var body = getParentModel();
      if (what == NanoForm.PODS) {
         on(pose, body.body, () -> {
            for (int side = -1; side <= 1; side += 2) {
               for (int i = 0; i < 6; i++) {
                  float a = i * Mth.PI / 3 + time * 0.35F, r = 0.42F * (1 - t) + 0.05F;
                  pose.pushPose();
                  pose.translate(side * 0.34F + Mth.cos(a) * r, -0.12F + Mth.sin(a) * r, 0.16F);
                  Draw.orb(vc, pose, 0.045F, i % 2 == 0 ? 0xFFFFFF : rgb, alpha * 0.8F);
                  pose.popPose();
               }
            }
         });
         return;
      }
      boolean left = what == NanoForm.SHIELD;
      float far = what == NanoForm.BLADE ? 1.45F : 1.05F, at = Mth.lerp(t, 0.1F, far);
      on(pose, left ? body.leftArm : body.rightArm, () -> {
         pose.translate(left ? 0.06F : -0.06F, 0, 0);
         for (int i = 0; i < 14; i++) {
            float y = at - i * 0.05F;
            if (y < 0) {
               break;
            }
            float a = y * 9 + time * 0.6F + (i % 2) * Mth.PI, r = 0.2F - i * 0.004F;
            pose.pushPose();
            pose.translate(Mth.cos(a) * r, y, Mth.sin(a) * r);
            Draw.orb(vc, pose, 0.04F * (1 - i / 16F), i < 3 ? 0xFFFFFF : rgb, alpha * (1 - i / 15F));
            pose.popPose();
         }
         pose.translate(0, at, 0);
         pose.mulPose(com.mojang.math.Axis.XP.rotationDegrees(90));
         Draw.ring(vc, pose, 0.17F, 0.22F, 20, time * 0.5F, 1, rgb, alpha * 0.9F);
         float lock = Mth.clamp((t - 0.8F) / 0.2F, 0, 1);
         if (lock > 0) {
            Draw.ring(vc, pose, 0.2F + lock * 0.35F, 0.23F + lock * 0.35F, 24, 0, 1, 0xFFFFFF, alpha * (1 - lock));
         }
      });
   }

   /** The autopilot: rings that sweep the wearer when it takes over, a quiet pair while it works, one that falls away after. */
   private static void pilot(PoseStack pose, VertexConsumer vc, Motion m, float partial, float time, int rgb) {
      if (!m.auto && m.release == 0) {
         return;
      }
      float in = m.engage == 0 ? 1 : Mth.clamp((Motion.ENGAGE - m.engage + partial) / Motion.ENGAGE, 0, 1), out = m.release == 0 ? 0 : (Motion.RELEASE - m.release + partial) / Motion.RELEASE;
      if (in < 1) {
         for (int i = 0; i < 3; i++) {
            float t = Mth.clamp(in * 1.7F - i * 0.16F, 0, 1);
            if (t > 0 && t < 1) {
               hoop(pose, vc, Mth.lerp(t, 1.5F, -0.6F), 0.62F + i * 0.05F, 0.03F, time * 0.3F, 1, rgb, Mth.sin(t * Mth.PI));
            }
         }
         float burst = Mth.clamp((in - 0.58F) / 0.3F, 0, 1);
         if (burst > 0 && burst < 1) {
            hoop(pose, vc, 0.35F, 0.4F + burst * 1.5F, 0.06F, 0, 1, 0xFFFFFF, 1 - burst);
         }
      }
      float a = m.release > 0 ? 1 - out : Mth.clamp((in - 0.6F) * 2.5F, 0, 1), drop = out * 1.2F, wide = 0.72F + out * 0.5F;
      hoop(pose, vc, 0.42F + drop + Mth.sin(time * 0.07F) * 0.05F, wide, 0.018F, time * 0.05F, 0.3F, rgb, a * 0.7F);
      hoop(pose, vc, 0.42F + drop + Mth.sin(time * 0.07F) * 0.05F, wide, 0.018F, time * 0.05F + Mth.PI, 0.3F, rgb, a * 0.7F);
      hoop(pose, vc, 0.34F + drop - Mth.sin(time * 0.07F) * 0.05F, wide - 0.1F, 0.01F, -time * 0.08F, 0.6F, 0xFFFFFF, a * 0.35F);
   }

   private static void hoop(PoseStack pose, VertexConsumer vc, float y, float r, float w, float turn, float part, int rgb, float alpha) {
      pose.pushPose();
      pose.translate(0, y, 0);
      pose.mulPose(com.mojang.math.Axis.XP.rotationDegrees(90));
      Draw.ring(vc, pose, r, r + w, 40, turn, part, rgb, alpha);
      pose.popPose();
   }

   private static void on(PoseStack pose, net.minecraft.client.model.geom.ModelPart part, Runnable draw) {
      pose.pushPose();
      part.translateAndRotate(pose);
      draw.run();
      pose.popPose();
   }
}
