package dev.skyforge.ai.heart;

import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.HumanoidArmorModel;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.client.model.geom.ModelLayers;
import net.minecraft.client.multiplayer.PlayerInfo;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.LivingEntityRenderer;
import net.minecraft.client.renderer.entity.layers.HumanoidArmorLayer;
import net.minecraft.client.resources.DefaultPlayerSkin;
import net.minecraft.client.resources.PlayerSkin;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;

/** The pilot's own skin, sitting on the floor with their hands on controls that aren't there. */
final class StandInLook extends LivingEntityRenderer<StandIn, PlayerModel<StandIn>> {
   private final PlayerModel<StandIn> wide, slim;

   StandInLook(EntityRendererProvider.Context c) {
      super(c, new Sitting(c, false), 0.5F);
      wide = model;
      slim = new Sitting(c, true);
      addLayer(new HumanoidArmorLayer<>(this, new HumanoidArmorModel<>(c.bakeLayer(ModelLayers.PLAYER_INNER_ARMOR)), new HumanoidArmorModel<>(c.bakeLayer(ModelLayers.PLAYER_OUTER_ARMOR)), c.getModelManager()));
   }

   private static PlayerSkin skin(StandIn s) {
      var net = Minecraft.getInstance().getConnection();
      PlayerInfo who = net == null || s.who() == null ? null : net.getPlayerInfo(s.who());
      return who != null ? who.getSkin() : s.who() == null ? DefaultPlayerSkin.get(s.getUUID()) : DefaultPlayerSkin.get(s.who());
   }

   @Override
   public void render(StandIn s, float yaw, float partial, PoseStack pose, MultiBufferSource buffers, int light) {
      model = skin(s).model() == PlayerSkin.Model.SLIM ? slim : wide;
      pose.pushPose();
      pose.translate(0, -0.62, 0);
      super.render(s, yaw, partial, pose, buffers, light);
      pose.popPose();
   }

   @Override
   public ResourceLocation getTextureLocation(StandIn s) {
      return skin(s).texture();
   }

   @Override
   protected boolean shouldShowName(StandIn s) {
      return false;
   }

   private static final class Sitting extends PlayerModel<StandIn> {
      Sitting(EntityRendererProvider.Context c, boolean slim) {
         super(c.bakeLayer(slim ? ModelLayers.PLAYER_SLIM : ModelLayers.PLAYER), slim);
      }

      @Override
      public void setupAnim(StandIn s, float swing, float amount, float age, float yaw, float pitch) {
         riding = true;
         young = false;
         super.setupAnim(s, 0, 0, age, 0, 14 + 2 * Mth.sin(age * 0.05F));
         rightArm.xRot = -0.95F + 0.05F * Mth.sin(age * 0.23F);
         leftArm.xRot = -0.95F + 0.05F * Mth.sin(age * 0.19F + 1);
         rightArm.yRot = -0.25F;
         leftArm.yRot = 0.25F;
         rightSleeve.copyFrom(rightArm);
         leftSleeve.copyFrom(leftArm);
         rightPants.copyFrom(rightLeg);
         leftPants.copyFrom(leftLeg);
         hat.copyFrom(head);
      }
   }
}
