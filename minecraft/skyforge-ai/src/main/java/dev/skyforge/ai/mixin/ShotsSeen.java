package dev.skyforge.ai.mixin;

import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.weapon.Weapons;
import net.minecraft.core.particles.ParticleOptions;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/** The rotary gun and the flamethrower only left dots in the air. Now their shots are sent out to be drawn too. */
@Mixin(value = Weapons.class, remap = false)
public abstract class ShotsSeen {
   @Shadow
   private static HitResult ray(ServerPlayer p, double range, float damage, double knock, Vec3 muzzle, ParticleOptions particle, double spread) {
      throw new AssertionError();
   }

   @Redirect(method = "tick", at = @At(value = "INVOKE", target = "Ldev/skyforge/weapon/Weapons;ray(Lnet/minecraft/server/level/ServerPlayer;DFDLnet/minecraft/world/phys/Vec3;Lnet/minecraft/core/particles/ParticleOptions;D)Lnet/minecraft/world/phys/HitResult;"))
   private static HitResult ai$ray(ServerPlayer p, double range, float damage, double knock, Vec3 muzzle, ParticleOptions particle, double spread) {
      boolean flame = particle == ParticleTypes.FLAME;
      int rgb = dev.skyforge.ai.arms.Fires.of(p, flame ? 0xFF8030 : 0xFFD070);
      HitResult hit = ray(p, range, damage, knock, muzzle, flame && rgb == 0xFF8030 ? particle : null, spread);
      Vec3 end = hit instanceof EntityHitResult e ? e.getEntity().getBoundingBox().getCenter() : hit.getLocation();
      // no width at all means a jet of fire
      PowerSystem.broadcast(p, new BeamPayload(muzzle, end, rgb, flame ? 0 : 0.02F, !flame && hit.getType() != HitResult.Type.MISS));
      return hit;
   }
}
