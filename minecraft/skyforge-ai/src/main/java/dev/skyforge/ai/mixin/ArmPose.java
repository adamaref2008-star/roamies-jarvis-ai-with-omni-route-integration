package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Motion;
import dev.skyforge.client.Poses;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = Poses.class, remap = false)
public abstract class ArmPose {
   /** Asked too early; {@link LatePose} asks again. */
   @Inject(method = "apply", at = @At("HEAD"), cancellable = true)
   private static void ai$wait(PlayerModel<?> m, LivingEntity e, float age, CallbackInfo ci) {
      if (!dev.skyforge.ai.motion.Flight.late) {
         ci.cancel();
      }
   }

   @Inject(method = "apply", at = @At("TAIL"))
   private static void ai$arms(PlayerModel<?> m, LivingEntity e, float age, CallbackInfo ci) {
      if (e instanceof Player) {
         Motion.of(e).apply(m, e, Mth.clamp(age - e.tickCount, 0, 1));
      }
   }
}
