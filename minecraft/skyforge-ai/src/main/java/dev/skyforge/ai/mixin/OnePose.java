package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.skyforge.ai.motion.Still;
import dev.skyforge.client.SuitModel;
import net.minecraft.client.model.Model;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.RenderLayerParent;
import net.minecraft.client.renderer.entity.layers.HumanoidArmorLayer;
import net.minecraft.client.renderer.entity.layers.RenderLayer;
import net.minecraft.resources.ResourceLocation;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The plates of a suit stand exactly as its wearer does, whatever else has been at the armour. */
@Mixin(value = HumanoidArmorLayer.class, priority = 3000)
public abstract class OnePose extends RenderLayer {
   private OnePose(RenderLayerParent parent) {
      super(parent);
   }

   @Inject(method = "renderModel(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;ILnet/minecraft/client/model/Model;ILnet/minecraft/resources/ResourceLocation;)V", at = @At("HEAD"))
   private void ai$same(PoseStack pose, MultiBufferSource buffers, int light, Model m, int argb, ResourceLocation paint, CallbackInfo ci) {
      if (m instanceof SuitModel) {
         Still.hold(getParentModel(), m);
      }
   }
}
