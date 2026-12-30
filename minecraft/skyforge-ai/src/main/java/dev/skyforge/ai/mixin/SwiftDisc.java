package dev.skyforge.ai.mixin;

import dev.skyforge.ai.gear.Gear;
import dev.skyforge.client.FlightController;
import dev.skyforge.suit.Upgrades;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/** Each Swift Disc counts as one more thruster upgrade. */
@Mixin(value = FlightController.class, remap = false)
public abstract class SwiftDisc {
   @Redirect(method = "*", at = @At(value = "INVOKE", target = "Ldev/skyforge/suit/Upgrades;thruster()I"))
   private static int ai$swift(Upgrades u) {
      var p = Minecraft.getInstance().player;
      return u.thruster() + (p == null ? 0 : Gear.swift(p));
   }
}
