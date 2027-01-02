package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.skyforge.client.CradleRenderer;
import dev.skyforge.deploy.CradleBlock;
import net.minecraft.client.renderer.MultiBufferSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The cradle has hands now. */
@Mixin(value = CradleRenderer.class, remap = false)
public abstract class CradleLook {
   @Inject(method = "render(Ldev/skyforge/deploy/CradleBlock$Entity;FLcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;II)V", at = @At("HEAD"), cancellable = true)
   private void ai$hands(CradleBlock.Entity be, float partial, PoseStack pose, MultiBufferSource buffers, int light, int overlay, CallbackInfo ci) {
      dev.skyforge.ai.rig.Cradle.render(be, partial, pose, buffers, light);
      ci.cancel();
   }
}
