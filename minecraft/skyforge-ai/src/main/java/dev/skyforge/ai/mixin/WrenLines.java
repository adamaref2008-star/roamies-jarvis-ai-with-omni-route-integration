package dev.skyforge.ai.mixin;

import dev.skyforge.client.Wren;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import dev.skyforge.ai.Link;

/** The suit's own remarks are also passed on, so the assistant can say them out loud. */
@Mixin(value = Wren.class, remap = false)
public abstract class WrenLines {
   @Inject(method = "say", at = @At("HEAD"), remap = false)
   private static void ai$heard(String text, CallbackInfo ci) {
      Link.suitSaid(text);
   }
}
