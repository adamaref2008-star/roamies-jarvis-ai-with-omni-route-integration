package suitlink.mixin;

import dev.skyforge.client.Wren;
import java.util.Queue;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** Lets an answer go ahead of the remarks that are still waiting to be shown. */
@Mixin(value = Wren.class, remap = false)
public interface WrenQueue {
   @Accessor(value = "LINES", remap = false)
   static Queue<String> suitlink$lines() {
      throw new AssertionError();
   }

   @Accessor(value = "age", remap = false)
   static void suitlink$age(int age) {
      throw new AssertionError();
   }
}
