package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Dress;
import dev.skyforge.ai.motion.Flight;
import dev.skyforge.ai.motion.GoliathLook;
import dev.skyforge.ai.motion.Motion;
import dev.skyforge.client.Poses;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The suit has the last word on the body it is on, and none at all on any other: without a suit, walking and everything else is left as it was found. */
@Mixin(value = PlayerModel.class, priority = 3000)
public abstract class LatePose {
   @Inject(method = "setupAnim(Lnet/minecraft/world/entity/LivingEntity;FFFFF)V", at = @At("TAIL"))
   private void ai$last(LivingEntity e, float limbSwing, float limbAmount, float age, float headYaw, float headPitch, CallbackInfo ci) {
      PlayerModel<?> m = (PlayerModel<?>)(Object)this;
      float partial = Mth.clamp(age - e.tickCount, 0, 1);
      Flight flight = e instanceof Player ? Motion.of(e).flight : null;
      if (flight == null || ai$suited(e) || !flight.still(partial)) {
         if (flight != null) {
            flight.put(m, partial);
         }
         Flight.late = true;
         try {
            Poses.apply(m, e, age);
         } finally {
            Flight.late = false;
         }
      }
      if (e instanceof Player p) {
         float right = m.rightLeg.xRot, left = m.leftLeg.xRot;
         Dress.pose(m, p, partial);
         GoliathLook.ride(m, p);
         if (ai$suited(e) || right != m.rightLeg.xRot || left != m.leftLeg.xRot) {
            m.rightPants.copyFrom(m.rightLeg);
            m.leftPants.copyFrom(m.leftLeg);
         }
         flight.keep(m, partial);
      }
   }

   @Unique
   private static boolean ai$suited(LivingEntity e) {
      return SuitHelper.worn(e, EquipmentSlot.CHEST) != null || SuitHelper.worn(e, EquipmentSlot.LEGS) != null || SuitHelper.worn(e, EquipmentSlot.FEET) != null || SuitHelper.worn(e, EquipmentSlot.HEAD) != null;
   }
}
