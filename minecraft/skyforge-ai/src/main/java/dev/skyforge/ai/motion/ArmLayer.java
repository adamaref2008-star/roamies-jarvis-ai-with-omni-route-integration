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
      Motion m = Motion.of(e);
      PosePayload state = ClientState.POSES.get(e.getId());
      float up = Mth.lerp(partial, m.raiseOld, m.raise);
      if (m.form == NanoForm.NONE && m.swing == 0 && up < 0.05F) {
         return;
      }
      VertexConsumer vc = Gfx.energy(buffers);
      int rgb = Motion.color(e);
      float grown = 1 - m.grow / (float)Motion.GROW, time = age;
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

   private static void on(PoseStack pose, net.minecraft.client.model.geom.ModelPart part, Runnable draw) {
      pose.pushPose();
      part.translateAndRotate(pose);
      draw.run();
      pose.popPose();
   }
}
