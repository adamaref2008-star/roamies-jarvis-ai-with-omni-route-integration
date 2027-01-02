package dev.skyforge.ai.mixin;

import dev.skyforge.client.FlightController;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.world.entity.player.Player;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.ModifyConstant;

/** Pulling back at speed used to brake with full force down to one speed and then hardly at all. Now the force fades with the speed, so forwards runs into backwards. */
@Mixin(value = FlightController.class, remap = false)
public abstract class EasyBrake {
   @Shadow
   private static Vec3 velocity;

   private static double ai$fast(Player p) {
      Suit s = SuitHelper.active(p);
      return s == null ? 0 : Mth.smoothstep(Mth.clamp((velocity.horizontalDistance() / Math.max(0.05, s.cruise * 1.25) - 1.1) / 1.4, 0, 1));
   }

   @ModifyConstant(method = "travel", constant = @Constant(doubleValue = 0.2, ordinal = 0))
   private static double ai$force(double old, Player p) {
      Suit s = SuitHelper.active(p);
      return Mth.lerp(ai$fast(p), s == null ? old : s.accel * 1.15, old);
   }

   @ModifyConstant(method = "travel", constant = @Constant(doubleValue = 0.6, ordinal = 0))
   private static double ai$bite(double old, Player p) {
      return Mth.lerp(ai$fast(p), 0.32, old);
   }

   @ModifyConstant(method = "travel", constant = @Constant(doubleValue = 0.38))
   private static double ai$ease(double old, Player p) {
      return 0.32;
   }
}
