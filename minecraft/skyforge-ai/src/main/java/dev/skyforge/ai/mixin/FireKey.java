package dev.skyforge.ai.mixin;

import dev.skyforge.client.ClientSetup;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.ModifyConstant;

/** R takes the suit off now, so firing starts out on Y for everyone. */
@Mixin(value = ClientSetup.class, remap = false)
public abstract class FireKey {
   @ModifyConstant(method = "<clinit>", constant = @Constant(intValue = 82))
   private static int ai$y(int r) {
      return 89;
   }
}
