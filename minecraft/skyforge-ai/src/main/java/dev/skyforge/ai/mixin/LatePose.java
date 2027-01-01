package dev.skyforge.ai.mixin;

import dev.skyforge.client.Poses;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Player Animator lays the flight on the limbs first (it goes at 2000); aiming, swings and shields come after it. */
@Mixin(value = PlayerModel.class, priority = 3000)
public abstract class LatePose {
   @Inject(method = "setupAnim(Lnet/minecraft/world/entity/LivingEntity;FFFFF)V", at = @At("TAIL"))
   private void ai$last(LivingEntity e, float limbSwing, float limbAmount, float age, float headYaw, float headPitch, CallbackInfo ci) {
      dev.skyforge.ai.motion.Flight.late = true;
      try {
         Poses.apply((PlayerModel<?>)(Object)this, e, age);
      } finally {
         dev.skyforge.ai.motion.Flight.late = false;
      }
      if (e instanceof net.minecraft.world.entity.player.Player p) {
         PlayerModel<?> m = (PlayerModel<?>)(Object)this;
         dev.skyforge.ai.motion.Dress.pose(m, p, net.minecraft.util.Mth.clamp(age - e.tickCount, 0, 1));
         dev.skyforge.ai.motion.GoliathLook.ride(m, p);
         m.rightPants.copyFrom(m.rightLeg);
         m.leftPants.copyFrom(m.leftLeg);
      }
   }
}
