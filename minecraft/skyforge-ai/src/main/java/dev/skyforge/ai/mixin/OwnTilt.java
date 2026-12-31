package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Motion;
import dev.skyforge.client.ClientSetup;
import net.neoforged.neoforge.client.event.RenderPlayerEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** A player the suit isn't flying is left entirely alone: another mod may be tilting them. */
@Mixin(value = ClientSetup.class, remap = false)
public abstract class OwnTilt {
   @Inject(method = "renderPre", at = @At("HEAD"), cancellable = true)
   private static void ai$pre(RenderPlayerEvent.Pre e, CallbackInfo ci) {
      if (Motion.of(e.getEntity()).flight.still(e.getPartialTick())) {
         ci.cancel();
      }
   }

   @Inject(method = "renderPost", at = @At("HEAD"), cancellable = true)
   private static void ai$post(RenderPlayerEvent.Post e, CallbackInfo ci) {
      if (Motion.of(e.getEntity()).flight.still(e.getPartialTick())) {
         ci.cancel();
      }
   }
}
