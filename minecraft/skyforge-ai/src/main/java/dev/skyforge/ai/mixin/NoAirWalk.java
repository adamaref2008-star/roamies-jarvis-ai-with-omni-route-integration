package dev.skyforge.ai.mixin;

import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

/** Legs don't walk on air: the game swings them for anyone who moves, also when nothing is under them. Jumps and steps keep theirs. */
@Mixin(LivingEntity.class)
public abstract class NoAirWalk {
   @Unique
   private int ai$air;

   @ModifyVariable(method = "updateWalkAnimation", at = @At("HEAD"), argsOnly = true)
   private float ai$legs(float speed) {
      if (!((Object)this instanceof Player p)) {
         return speed;
      }
      boolean up = !p.onGround() && !p.isInWater() && !p.onClimbable() && !p.isPassenger();
      ai$air = up && Math.abs(p.getY() - p.yo) < 0.06 ? ai$air + 1 : up && ai$air > 5 ? ai$air : 0;      // a jump is never level for long
      return p.getAbilities().flying && up || ai$air > 5 ? 0 : speed * (up ? Mth.clamp(1 - ai$air / 5F, 0, 1) : 1);
   }
}
