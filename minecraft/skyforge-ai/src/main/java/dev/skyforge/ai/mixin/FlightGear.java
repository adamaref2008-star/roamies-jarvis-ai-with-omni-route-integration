package dev.skyforge.ai.mixin;

import dev.skyforge.client.FlightController;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** The boost gear stays in after a double tap forward; autopilot must be able to take it out. */
@Mixin(value = FlightController.class, remap = false)
public interface FlightGear {
   @Accessor(value = "gear", remap = false)
   static void ai$gear(int gear) {
      throw new AssertionError();
   }
}
