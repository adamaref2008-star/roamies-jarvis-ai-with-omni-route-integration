package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.skyforge.ai.motion.Kit;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Tells {@link DarkCoat} whose suit is being painted. */
@Mixin(targets = "dev.skyforge.client.SuitRender$SuitLayer")
public abstract class DarkLayer {
   private static final String RENDER = "render(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;ILnet/minecraft/world/entity/LivingEntity;FFFFFF)V";

   @Inject(method = RENDER, at = @At("HEAD"))
   private void ai$start(PoseStack pose, MultiBufferSource buffers, int light, LivingEntity e, float a, float b, float c, float d, float f, float g, CallbackInfo ci) {
      Kit.coat = Kit.dark(e);
   }

   @Inject(method = RENDER, at = @At("RETURN"))
   private void ai$end(PoseStack pose, MultiBufferSource buffers, int light, LivingEntity e, float a, float b, float c, float d, float f, float g, CallbackInfo ci) {
      Kit.coat = 0;
   }
}
