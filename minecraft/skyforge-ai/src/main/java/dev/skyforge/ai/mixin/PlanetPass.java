package dev.skyforge.ai.mixin;

import dev.skyforge.ai.space.Stars;
import dev.skyforge.ai.space.Voyage;
import earth.terrarium.adastra.api.planets.Planet;
import earth.terrarium.adastra.common.utils.ModUtils;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Ad Astra lets only rockets through. A sealed suit that has climbed there itself counts as one, as far as it can reach. */
@Pseudo
@Mixin(value = ModUtils.class, remap = false)
public abstract class PlanetPass {
   @Inject(method = "canTeleportToPlanet", at = @At("RETURN"), cancellable = true)
   private static void ai$suit(Player p, Planet to, CallbackInfoReturnable<Boolean> cir) {
      if (!cir.getReturnValueZ() && Voyage.asked(p) && Voyage.reach(p) >= to.tier() && Stars.open(to.dimension())) {
         cir.setReturnValue(true);
      }
      if (cir.getReturnValueZ()) {
         Voyage.chosen(p);
      }
   }
}
