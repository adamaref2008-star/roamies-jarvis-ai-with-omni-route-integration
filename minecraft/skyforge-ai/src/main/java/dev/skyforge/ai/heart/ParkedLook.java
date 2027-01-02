package dev.skyforge.ai.heart;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.motion.Jets;
import dev.skyforge.ai.motion.Plates;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.client.gfx.Gfx;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.model.ArmorStandArmorModel;
import net.minecraft.client.model.geom.ModelLayers;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.ArmorStandRenderer;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.RenderLayerParent;
import net.minecraft.client.renderer.entity.layers.HumanoidArmorLayer;
import net.minecraft.client.renderer.entity.layers.RenderLayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.decoration.ArmorStand;

/** Draws a parked suit without the stand: whole when it stands, its plates apart while someone gets in or out. */
public final class ParkedLook extends ArmorStandRenderer {
   public ParkedLook(EntityRendererProvider.Context c) {
      super(c);
      layers.clear();
      addLayer(new HumanoidArmorLayer<>(this, new ArmorStandArmorModel(c.bakeLayer(ModelLayers.ARMOR_STAND_INNER_ARMOR)), new ArmorStandArmorModel(c.bakeLayer(ModelLayers.ARMOR_STAND_OUTER_ARMOR)), c.getModelManager()) {
         @Override
         public void render(PoseStack pose, MultiBufferSource buffers, int light, ArmorStand e, float a, float b, float partial, float age, float yaw, float pitch) {
            if (((ParkedSuit)e).open(partial) < 0.02F) {
               super.render(pose, buffers, light, e, a, b, partial, age, yaw, pitch);
            }
         }
      });
      addLayer(new SuitRender.SuitLayer<>(this) {
         @Override
         public void render(PoseStack pose, MultiBufferSource buffers, int light, ArmorStand e, float a, float b, float partial, float age, float yaw, float pitch) {
            if (((ParkedSuit)e).open(partial) < 0.02F) {
               super.render(pose, buffers, light, e, a, b, partial, age, yaw, pitch);
            }
         }
      });
      addLayer(new Apart(this));
   }

   @Override
   protected RenderType getRenderType(ArmorStand e, boolean seen, boolean ghost, boolean glowing) {
      return null;
   }

   @Override
   protected void setupRotations(ArmorStand e, PoseStack pose, float age, float yaw, float partial, float scale) {
      super.setupRotations(e, pose, age, yaw, partial, scale);
      pose.mulPose(Axis.YP.rotationDegrees(((ParkedSuit)e).spin(partial)));
      float air = ((ParkedSuit)e).tilt(partial);
      if (air > 0) {
         pose.translate(0, 0.95F, 0);
         pose.mulPose(Axis.XP.rotationDegrees(-68 * air));
         pose.translate(0, -0.95F, 0);
      }
   }

   private static final class Apart extends RenderLayer<ArmorStand, ArmorStandArmorModel> {
      Apart(RenderLayerParent<ArmorStand, ArmorStandArmorModel> parent) {
         super(parent);
      }

      @Override
      public void render(PoseStack pose, MultiBufferSource buffers, int light, ArmorStand e, float a, float b, float partial, float age, float yaw, float pitch) {
         ParkedSuit s = (ParkedSuit)e;
         float open = s.open(partial), air = s.air(partial);
         if (open >= 0.02F) {
            for (EquipmentSlot slot : SuitHelper.ARMOR) {
               if (s.getItemBySlot(slot).getItem() instanceof SuitArmorItem armor) {
                  SuitModel m = SuitRender.model(armor.suit, slot, s);
                  getParentModel().copyPropertiesTo((net.minecraft.client.model.HumanoidModel<ArmorStand>)(net.minecraft.client.model.HumanoidModel<?>)m);
                  m.showOnly(slot);
                  var paint = SuitArmorItem.texture(armor.suit, SuitArmorItem.paint(s.getItemBySlot(slot)), false);
                  // a ripple: the first plates are well out before the last ones start
                  Plates.draw(m, pose, buffers.getBuffer(Gfx.clearCoat() ? SuitTypes.coat(paint) : RenderType.armorCutoutNoCull(paint)), light, -1, 1.1F,
                     order -> 1 - 0.6F * Mth.clamp(open * 1.5F - order * 0.5F, 0, 1), null);
               }
            }
         }
         if (air > 0.05F) {
            var own = Forge.of(s.suit());
            Jets.who = s.getId() + 1;
            Jets.count = 0;
            Jets.flame = own == null ? -1 : own.flame;
            for (ModelPart leg : new ModelPart[]{getParentModel().rightLeg, getParentModel().leftLeg}) {
               pose.pushPose();
               leg.translateAndRotate(pose);
               pose.translate(0, 12.6F / 16, 0);
               Jets.plume(pose, Gfx.fire(buffers), air, 1, age);
               pose.popPose();
            }
         }
      }
   }
}
