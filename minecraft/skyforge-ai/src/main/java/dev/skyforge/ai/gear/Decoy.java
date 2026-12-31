package dev.skyforge.ai.gear;

import dev.skyforge.suit.SuitHelper;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

/** Light in the shape of the wearer. Runs about, draws the mobs away, bursts at a touch, and is never saved or dropped. */
public final class Decoy extends Guard {
   private int left = 200;
   private Vec3 way = Vec3.ZERO;

   public Decoy(EntityType<? extends Guard> type, Level level) {
      super(type, level);
   }

   static void send(ServerPlayer p, int ticks, double reach) {
      ServerLevel level = p.serverLevel();
      for (int i = 0; i < 3; i++) {
         Decoy d = Gear.DECOY.get().create(level);
         if (d == null) {
            continue;
         }
         float yaw = p.getYRot() + (i - 1) * 100;
         d.moveTo(p.getX(), p.getY(), p.getZ(), yaw, 0);
         d.yBodyRot = d.yHeadRot = yaw;
         d.left = ticks;
         d.way = p.position().add(Vec3.directionFromRotation(0, yaw).scale(9));
         for (EquipmentSlot s : SuitHelper.ARMOR) {
            d.setItemSlot(s, p.getItemBySlot(s).copy());
         }
         if (level.addFreshEntity(d)) {
            for (Mob m : level.getEntitiesOfClass(Mob.class, p.getBoundingBox().inflate(reach), k -> !(k instanceof Guard) && (k.getTarget() == p || k.getTarget() == null && k instanceof net.minecraft.world.entity.monster.Enemy))) {
               if (m.getId() % 3 == i) {
                  m.setTarget(d);
               }
            }
         }
      }
      level.sendParticles(ParticleTypes.FLASH, p.getX(), p.getY() + 1, p.getZ(), 1, 0, 0, 0, 0);
   }

   @Override
   protected void customServerAiStep() {
      if (onGround() && getNavigation().isDone()) {   // first straight away from the wearer, then anywhere
         getNavigation().moveTo(way.x, way.y, way.z, 1.3);
         way = position().add((random.nextDouble() - 0.5) * 12, 0, (random.nextDouble() - 0.5) * 12);
      }
      if (tickCount % 4 == 0) {
         ((ServerLevel)level()).sendParticles(ParticleTypes.ELECTRIC_SPARK, getX(), getY() + 1, getZ(), 2, 0.3, 0.6, 0.3, 0.02);
      }
      if (left-- <= 0) {
         burst();
      }
   }

   private void burst() {
      if (level() instanceof ServerLevel s && !isRemoved()) {
         s.sendParticles(ParticleTypes.END_ROD, getX(), getY() + 1, getZ(), 30, 0.3, 0.7, 0.3, 0.08);
         s.playSound(null, this, SoundEvents.ILLUSIONER_CAST_SPELL, getSoundSource(), 0.6F, 1.8F);
         discard();
      }
   }

   @Override
   public boolean hurt(DamageSource by, float amount) {
      if (!level().isClientSide && tickCount > 5) {
         burst();
      }
      return false;
   }

   @Override
   public void die(DamageSource by) {
      burst();
   }

   @Override
   protected InteractionResult mobInteract(Player p, InteractionHand hand) {
      return InteractionResult.PASS;
   }

   @Override
   public boolean shouldBeSaved() {
      return false;
   }

   @Override
   public boolean isPushable() {
      return false;
   }

   @Override
   protected void doPush(Entity e) {
   }
}
