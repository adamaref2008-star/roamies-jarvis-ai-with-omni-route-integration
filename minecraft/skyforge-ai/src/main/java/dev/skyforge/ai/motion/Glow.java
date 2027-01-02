package dev.skyforge.ai.motion;

import net.minecraft.world.entity.LivingEntity;

/** The light in the palm. */
public final class Glow {
   private Glow() {
   }

   public static int palm(LivingEntity e) {
      return Motion.fire(e);
   }
}
