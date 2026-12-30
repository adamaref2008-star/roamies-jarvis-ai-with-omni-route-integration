package dev.skyforge.ai.mixin;

import dev.skyforge.client.Hud;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.ModifyConstant;
import dev.skyforge.ai.Link;

/** The name over the suit's lines: whoever is on, while the link is up. */
@Mixin(value = Hud.class, remap = false)
public abstract class HudName {
   @ModifyConstant(method = "render", constant = @Constant(stringValue = "WREN"), remap = false)
   private static String ai$name(String old) {
      return Link.up() ? Link.name : old;
   }
}
