package dev.skyforge.ai.gear;

import net.minecraft.client.model.HumanoidArmorModel;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelLayers;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.HumanoidMobRenderer;
import net.minecraft.client.renderer.entity.layers.HumanoidArmorLayer;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;

/** A plain dark frame under whatever suit it was given. */
public final class GuardLook extends HumanoidMobRenderer<Guard, PlayerModel<Guard>> {
   private static final ResourceLocation SKIN = ResourceLocation.fromNamespaceAndPath("skyforge", "textures/entity/guard.png");

   public GuardLook(EntityRendererProvider.Context c) {
      super(c, new Stance(c), 0.5F);
      addLayer(new HumanoidArmorLayer<>(this, new HumanoidArmorModel<>(c.bakeLayer(ModelLayers.PLAYER_INNER_ARMOR)),
         new HumanoidArmorModel<>(c.bakeLayer(ModelLayers.PLAYER_OUTER_ARMOR)), c.getModelManager()));
   }

   @Override
   public ResourceLocation getTextureLocation(Guard g) {
      return SKIN;
   }

   /** Stands like a sentry: chest up, arms off the sides, and a straight arm for every shot. */
   private static final class Stance extends PlayerModel<Guard> {
      Stance(EntityRendererProvider.Context c) {
         super(c.bakeLayer(ModelLayers.PLAYER), false);
      }

      @Override
      public void setupAnim(Guard g, float swing, float amount, float age, float yaw, float pitch) {
         super.setupAnim(g, swing, amount, age, yaw, pitch);
         float still = 1 - Math.min(1, amount * 2), breath = Mth.sin(age * 0.06F) * 0.03F;
         rightArm.zRot += 0.16F * still + breath;
         leftArm.zRot -= 0.16F * still + breath;
         if (attackTime > 0) {
            float k = Mth.sin(Mth.clamp(attackTime * 1.1F, 0, 1) * Mth.PI);
            rightArm.xRot = Mth.lerp(k, rightArm.xRot, -Mth.HALF_PI + head.xRot);
            rightArm.yRot = Mth.lerp(k, rightArm.yRot, head.yRot - 0.05F);
            rightArm.zRot = Mth.lerp(k, rightArm.zRot, 0);
         }
         rightSleeve.copyFrom(rightArm);
         leftSleeve.copyFrom(leftArm);
      }
   }
}
