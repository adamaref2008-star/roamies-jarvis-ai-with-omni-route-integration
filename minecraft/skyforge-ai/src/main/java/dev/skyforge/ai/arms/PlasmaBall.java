package dev.skyforge.ai.arms;

import dev.skyforge.ai.gear.Steam;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.weapon.Weapons;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.entity.projectile.ProjectileUtil;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/** A ball of plasma on its way. It is really there: what you see is where it is, and it bursts on what it meets. */
public final class PlasmaBall extends Projectile {
   private static final EntityDataAccessor<Integer> COLOR = SynchedEntityData.defineId(PlasmaBall.class, EntityDataSerializers.INT);
   private static final EntityDataAccessor<Float> SIZE = SynchedEntityData.defineId(PlasmaBall.class, EntityDataSerializers.FLOAT);
   private float damage;
   private boolean wet;

   public PlasmaBall(EntityType<? extends PlasmaBall> type, Level level) {
      super(type, level);
      noPhysics = true;
   }

   PlasmaBall(ServerPlayer p, Vec3 from, Vec3 way, float damage, float charge, int rgb) {
      this(Guns.PLASMA.get(), p.level());
      setOwner(p);
      setPos(from.x, from.y - 0.25, from.z);
      setDeltaMovement(way.scale(1.5));
      this.damage = damage;
      wet = p.isUnderWater();
      entityData.set(COLOR, rgb);
      entityData.set(SIZE, 0.16F + 0.16F * charge);
   }

   @Override
   protected void defineSynchedData(SynchedEntityData.Builder b) {
      b.define(COLOR, 0x7FE8FF);
      b.define(SIZE, 0.2F);
   }

   public int color() {
      return entityData.get(COLOR);
   }

   public float size() {
      return entityData.get(SIZE);
   }

   @Override
   protected boolean canHitEntity(Entity e) {
      return super.canHitEntity(e) && (!(getOwner() instanceof ServerPlayer p) || Weapons.isTarget(p, e));
   }

   @Override
   public boolean isNoGravity() {
      return true;
   }

   @Override
   public void tick() {
      super.tick();
      Vec3 v = getDeltaMovement();
      if (!level().isClientSide) {
         if (tickCount > 60) {
            discard();
            return;
         }
         HitResult hit = ProjectileUtil.getHitResultOnMoveVector(this, this::canHitEntity);
         Vec3 next = position().add(v);
         boolean water = !wet && level().getFluidState(net.minecraft.core.BlockPos.containing(next)).is(FluidTags.WATER);
         if (hit.getType() != HitResult.Type.MISS || water) {
            burst(hit.getType() != HitResult.Type.MISS ? hit.getLocation() : next, v.normalize());
            return;
         }
      }
      setPos(getX() + v.x, getY() + v.y, getZ() + v.z);
   }

   private void burst(Vec3 at, Vec3 way) {
      if (getOwner() instanceof ServerPlayer p && p.level() == level()) {
         double r = 2 + size() * 5;
         for (LivingEntity e : level().getEntitiesOfClass(LivingEntity.class, AABB.ofSize(at, r * 2, r * 2, r * 2), k -> Weapons.isTarget(p, k))) {
            double far = Math.max(0, e.getBoundingBox().getCenter().distanceTo(at) - e.getBbWidth() * 0.5);
            if (far < r) {
               float k = (float)(1 - 0.7 * far / r);
               e.hurt(damageSources().playerAttack(p), damage * k);
               Vec3 away = e.position().subtract(at);
               Guns.throwBack(e, far < 0.8 ? way : away.normalize(), 0.9F * k);
            }
         }
         Guns.spread(p, new Parts.Build(Gun.PLASMA, Guns.parts(p)), null, at, damage, color());
         Steam.boil(p, at.subtract(way.scale(1.6)), at, 2);
         PowerSystem.broadcast(p, new BeamPayload(at.subtract(way.scale(0.6)), at, color(), Gun.BURST_OPEN, true));
         level().playSound(null, at.x, at.y, at.z, ModContent.BOOM.get(), net.minecraft.sounds.SoundSource.PLAYERS, 0.9F, 1.5F);
      }
      discard();
   }
}
