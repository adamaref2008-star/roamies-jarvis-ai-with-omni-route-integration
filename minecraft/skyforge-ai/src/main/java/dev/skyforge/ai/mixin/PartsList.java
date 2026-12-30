package dev.skyforge.ai.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.suit.Suit;
import dev.skyforge.workshop.Blueprints;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

@Mixin(value = Blueprints.class, remap = false)
public abstract class PartsList {
   @ModifyVariable(method = "assemble", at = @At("HEAD"), argsOnly = true)
   private static Suit ai$base(Suit suit) {
      return Forge.base(suit);
   }
}
