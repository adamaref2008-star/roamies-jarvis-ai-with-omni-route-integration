package dev.skyforge.ai.mixin;

import dev.skyforge.ai.heart.Made;
import dev.skyforge.suit.Suit;
import dev.skyforge.workshop.WorkshopMenu;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** A suit built at the Workshop counts as a suit made. */
@Mixin(value = WorkshopMenu.class, remap = false)
public abstract class WorkshopMade {
   @Inject(method = "assemble", at = @At("RETURN"))
   private void ai$made(ServerPlayer p, Suit suit, CallbackInfoReturnable<Boolean> cir) {
      if (cir.getReturnValue()) {
         Made.add(p);
      }
   }
}
