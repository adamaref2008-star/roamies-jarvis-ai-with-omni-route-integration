package dev.skyforge.ai.mixin;

import dev.skyforge.client.Fx;
import dev.skyforge.client.Poses;
import dev.skyforge.net.PosePayload;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/** Only flight and weapons move the wearer's body. Seating a core or being suited up by a machine leaves it to the game. */
@Mixin(value = Poses.class, remap = false)
public abstract class PlainBody {
   @Redirect(method = "apply", at = @At(value = "FIELD", target = "Ldev/skyforge/client/Fx$State;coreAge:I"))
   private static int ai$core(Fx.State s) {
      return 1000;
   }

   @Redirect(method = "apply", at = @At(value = "INVOKE", target = "Ldev/skyforge/net/PosePayload;has(I)Z"))
   private static boolean ai$machine(PosePayload state, int flag) {
      return false;
   }

   /** The arm that aims is brought up by {@link dev.skyforge.ai.motion.Motion}, in a movement instead of a jump. */
   @Redirect(method = "apply", at = @At(value = "INVOKE", target = "Ldev/skyforge/net/PosePayload;firing()Z"))
   private static boolean ai$aim(PosePayload state) {
      return false;
   }
}
