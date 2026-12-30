package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Hands;
import dev.skyforge.client.ClientSetup;
import dev.skyforge.client.FlightController;
import net.minecraft.client.Minecraft;
import net.neoforged.neoforge.client.event.RenderHandEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = ClientSetup.class, remap = false)
public abstract class ShieldHand {
   @Inject(method = "secondHand", at = @At("HEAD"), cancellable = true)
   private static void ai$shield(RenderHandEvent e, CallbackInfo ci) {
      var p = Minecraft.getInstance().player;
      if (p != null && FlightController.flying(p) && Hands.shield(e)) {
         ci.cancel();
      }
   }
}
