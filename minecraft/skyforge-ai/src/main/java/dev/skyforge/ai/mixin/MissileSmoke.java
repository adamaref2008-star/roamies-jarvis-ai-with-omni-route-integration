package dev.skyforge.ai.mixin;

import dev.skyforge.weapon.MissileEntity;
import net.minecraft.core.particles.ParticleOptions;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/** The square smoke behind a missile and in its blast is left out: the soft kind is drawn instead. */
@Mixin(value = MissileEntity.class)
public abstract class MissileSmoke {
   @Redirect(method = "tick", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/level/Level;addParticle(Lnet/minecraft/core/particles/ParticleOptions;DDDDDD)V"))
   private void ai$trail(Level level, ParticleOptions kind, double x, double y, double z, double vx, double vy, double vz) {
   }

   @Redirect(method = "detonate", remap = false, at = @At(value = "INVOKE",
      target = "Lnet/minecraft/server/level/ServerLevel;sendParticles(Lnet/minecraft/core/particles/ParticleOptions;DDDIDDDD)I"))
   private int ai$burst(ServerLevel level, ParticleOptions kind, double x, double y, double z, int n, double a, double b, double c, double speed) {
      return 0;
   }
}
