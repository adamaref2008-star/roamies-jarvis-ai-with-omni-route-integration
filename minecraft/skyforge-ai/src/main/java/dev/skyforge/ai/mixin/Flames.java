package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.motion.Jets;
import dev.skyforge.client.SuitRender;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = SuitRender.SuitLayer.class, remap = false)
public abstract class Flames {
   @Inject(method = "plume", at = @At("HEAD"), cancellable = true)
   private void ai$jet(PoseStack pose, VertexConsumer vc, float throttle, float size, float time, CallbackInfo ci) {
      Jets.plume(pose, vc, throttle, size, time);
      ci.cancel();
   }
}
