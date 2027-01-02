package dev.skyforge.ai.rig;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.skyforge.client.Draw;
import dev.skyforge.client.HardSurface;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.SuitArmorItem;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;

/** A machine arm: a turning foot, two links, a wrist, and either a hand with three jointed fingers or a welding head. */
public final class Arm {
   public static final float LINK = 1.1F, ROOT_Y = 0.36F;
   private static final ModelPart FOOT = part(c().texOffs(96, 32).addBox(-3.6F, 0, -3.6F, 7.2F, 1.6F, 7.2F).texOffs(0, 32).addBox(-2.8F, 1.6F, -2.8F, 5.6F, 1.2F, 5.6F));
   private static final ModelPart YOKE = part(c().texOffs(64, 32).addBox(-1.9F, 2.6F, -2.6F, 3.8F, 4.4F, 1.2F).texOffs(64, 32).addBox(-1.9F, 2.6F, 1.4F, 3.8F, 4.4F, 1.2F).texOffs(0, 32).addBox(-1.3F, 4.5F, -3.0F, 2.6F, 2.6F, 6));
   private static final ModelPart UPPER = part(c().texOffs(0, 32).addBox(0, -1.5F, -1.4F, 8, 3, 2.8F).texOffs(0, 32).addBox(7.8F, -1.15F, -1.1F, 9, 2.3F, 2.2F).texOffs(96, 32).addBox(1.5F, 1.4F, -0.5F, 13, 0.8F, 1)
      .texOffs(96, 32).addBox(2.5F, -1.9F, -0.9F, 4.5F, 0.5F, 1.8F).texOffs(64, 32).addBox(16.1F, -1.6F, -1.9F, 3, 3.2F, 3.8F));
   private static final ModelPart PISTON = part(c().texOffs(32, 32).addBox(0, -0.55F, -0.55F, 7, 1.1F, 1.1F)), ROD = part(c().texOffs(96, 32).addBox(0, -0.3F, -0.3F, 8, 0.6F, 0.6F));
   private static final ModelPart LOWER = part(c().texOffs(32, 32).addBox(1, -1.1F, -1.05F, 7.5F, 2.2F, 2.1F).texOffs(32, 32).addBox(8.4F, -0.75F, -0.75F, 6.6F, 1.5F, 1.5F).texOffs(96, 32).addBox(2, 1, -0.4F, 5, 0.6F, 0.8F)
      .texOffs(64, 32).addBox(14.2F, -1.15F, -1.15F, 1.8F, 2.3F, 2.3F));
   private static final ModelPart PALM = part(c().texOffs(0, 32).addBox(0, -1.1F, -1.1F, 1.6F, 2.2F, 2.2F).texOffs(96, 32).addBox(1.5F, -0.7F, -0.7F, 0.6F, 1.4F, 1.4F));
   private static final ModelPart FINGER = part(c().texOffs(64, 32).addBox(-0.2F, -0.4F, -0.5F, 2.3F, 0.8F, 1).texOffs(96, 32).addBox(0.3F, 0.35F, -0.3F, 1.4F, 0.25F, 0.6F));
   private static final ModelPart TIP = part(c().texOffs(0, 32).addBox(-0.15F, -0.3F, -0.4F, 1.9F, 0.6F, 0.8F).texOffs(96, 32).addBox(1.5F, -0.4F, -0.3F, 0.6F, 0.45F, 0.6F));
   private static final ModelPart TORCH = part(c().texOffs(64, 32).addBox(1.5F, -0.75F, -0.75F, 2, 1.5F, 1.5F).texOffs(96, 32).addBox(3.4F, -0.4F, -0.4F, 1.8F, 0.8F, 0.8F).texOffs(0, 32).addBox(0.8F, 0.9F, -0.35F, 2.4F, 0.5F, 0.7F));
   public static final ModelPart PLATE = part(c().texOffs(64, 32).addBox(0, -1.7F, -1.5F, 0.55F, 3.4F, 3).texOffs(96, 32).addBox(0.45F, -0.9F, -0.8F, 0.4F, 1.8F, 1.6F));

   private Arm() {
   }

   private static CubeListBuilder c() {
      return CubeListBuilder.create();
   }

   public static ModelPart part(CubeListBuilder cubes) {
      MeshDefinition mesh = new MeshDefinition();
      mesh.getRoot().addOrReplaceChild("p", cubes, PartPose.ZERO);
      ModelPart p = LayerDefinition.create(mesh, 128, 128).bakeRoot().getChild("p");
      HardSurface.apply(p, null);
      return p;
   }

   public static RenderType metal() {
      return Gfx.clearCoat() ? SuitTypes.coat(SuitArmorItem.file("cradle")) : RenderType.armorCutoutNoCull(SuitArmorItem.file("cradle"));
   }

   private static void draw(ModelPart p, PoseStack pose, MultiBufferSource buffers, int light) {
      p.render(pose, buffers.getBuffer(metal()), light, OverlayTexture.NO_OVERLAY);
   }

   /**
    * Drawn in a pose whose x points from the middle of the machine to this arm's foot.
    * {@code swing}: sideways turn at the foot; {@code grip}: 0 open hand, 1 closed, below 0 a welding head; {@code roll}: turn of the wrist.
    */
   public static void draw(PoseStack pose, MultiBufferSource buffers, int light, float root, float reach, float height, float swing, float grip, float roll, boolean plate, int glow, float lit) {
      pose.pushPose();
      pose.translate(root, 0, 0);
      draw(FOOT, pose, buffers, light);
      pose.mulPose(Axis.YP.rotation(swing));
      draw(YOKE, pose, buffers, light);
      float dx = reach - root, dy = height - ROOT_Y, d = Mth.clamp((float)Math.sqrt(dx * dx + dy * dy), 0.05F, LINK * 2 - 0.01F);
      float first = (float)(Math.atan2(dy, dx) - Math.acos(Mth.clamp(d / (LINK * 2), -1, 1))), ex = Mth.cos(first) * LINK, ey = Mth.sin(first) * LINK, second = (float)Math.atan2(dy - ey, dx - ex);
      VertexConsumer vc = Gfx.energy(buffers);
      pose.translate(0, ROOT_Y, 0);
      pose.pushPose();
      pose.mulPose(Axis.ZP.rotation(first));
      draw(UPPER, pose, buffers, light);
      // the ram that straightens the elbow: it really does get longer and shorter
      float bend = second - first, px = 0.3F, py = 0.13F, qx = LINK + Mth.cos(bend) * 0.28F, qy = Mth.sin(bend) * 0.28F + 0.08F, run = (float)Math.hypot(qx - px, qy - py);
      pose.pushPose();
      pose.translate(px, py, 0);
      pose.mulPose(Axis.ZP.rotation((float)Math.atan2(qy - py, qx - px)));
      draw(PISTON, pose, buffers, light);
      pose.translate(run - 0.5F, 0, 0);
      draw(ROD, pose, buffers, light);
      pose.popPose();
      vc = Gfx.energy(buffers);
      Draw.beam(vc, pose, new Vec3(0.18, 0, -0.1), new Vec3(0.92, 0, -0.1), 0.018F, glow, 0.35F + 0.65F * lit);
      Draw.beam(vc, pose, new Vec3(0.18, 0, 0.1), new Vec3(0.92, 0, 0.1), 0.018F, glow, 0.35F + 0.65F * lit);
      pose.translate(LINK, 0, 0);
      Draw.orb(vc, pose, 0.055F, glow, 0.5F + 0.5F * lit);
      pose.mulPose(Axis.ZP.rotation(bend));
      draw(LOWER, pose, buffers, light);
      pose.translate(LINK - 0.1F, 0, 0);
      pose.mulPose(Axis.ZP.rotation(-second * 0.5F));                      // the wrist keeps the hand nearly level
      pose.mulPose(Axis.XP.rotation(roll));
      draw(PALM, pose, buffers, light);
      if (grip < 0) {
         draw(TORCH, pose, buffers, light);
         pose.translate(0.36, 0, 0);
         Draw.orb(Gfx.energy(buffers), pose, 0.05F + 0.12F * lit, lit > 0.3F ? 0xFFC070 : glow, 0.6F + 0.4F * lit);
      } else {
         for (int f = 0; f < 3; f++) {
            pose.pushPose();
            pose.mulPose(Axis.XP.rotation(f * Mth.TWO_PI / 3));
            pose.translate(0.09F, 0.06F, 0);
            pose.mulPose(Axis.ZP.rotation(Mth.lerp(grip, 1.0F, 0.34F)));
            draw(FINGER, pose, buffers, light);
            pose.translate(0.125F, 0, 0);
            pose.mulPose(Axis.ZP.rotation(Mth.lerp(grip, -0.35F, -0.95F)));
            draw(TIP, pose, buffers, light);
            pose.popPose();
         }
         if (plate) {
            pose.pushPose();
            pose.translate(0.2, 0, 0);
            draw(PLATE, pose, buffers, light);
            pose.popPose();
         }
         pose.translate(0.12, 0, 0);
         Draw.orb(Gfx.energy(buffers), pose, 0.035F + 0.02F * lit, glow, 0.9F);
      }
      pose.popPose();
      pose.popPose();
   }

   public static void ring(PoseStack pose, VertexConsumer vc, float y, float in, float out, int sides, float turn, float arc, int colour, float alpha) {
      pose.pushPose();
      pose.translate(0, y, 0);
      pose.mulPose(Axis.XP.rotationDegrees(90));
      Draw.ring(vc, pose, in, out, sides, turn, arc, colour, alpha);
      pose.popPose();
   }
}
