package dev.skyforge.ai.mixin;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.skyforge.ai.motion.Loom;
import dev.skyforge.client.Draw;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = Draw.class, remap = false)
public abstract class CoreLight {
   @Inject(method = "galaxy", at = @At("HEAD"), cancellable = true)
   private static void ai$leaves(VertexConsumer vc, PoseStack pose, float size, float turn, float open, int inner, int outer, float alpha, CallbackInfo ci) {
      Loom.light(vc, pose, size, turn, open, inner, outer, alpha);
      ci.cancel();
   }
}
