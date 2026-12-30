package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.SuitUp;
import dev.skyforge.deploy.Hangar;
import dev.skyforge.power.SuitData;
import dev.skyforge.suit.DeployStyle;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.ModifyConstant;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

/** A machine takes its time over each piece, long enough to see the plates go in, and does nano suits too. */
@Mixin(value = Hangar.class, remap = false)
public abstract class Assembly {
   @ModifyConstant(method = "tick", constant = @Constant(intValue = 26))
   private static int ai$gap(int old) {
      return SuitUp.GAP;
   }

   @ModifyConstant(method = "tick", constant = @Constant(intValue = 20))
   private static int ai$travel(int old) {
      return SuitUp.TRAVEL;
   }

   @ModifyVariable(method = "tick", at = @At("STORE"), ordinal = 0)
   private static DeployStyle ai$style(DeployStyle style, ServerPlayer p, SuitData d) {
      return d.onCradle && style == DeployStyle.NANO ? DeployStyle.SEQUENCE : style;
   }
}
