package dev.skyforge.ai.gear;

import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.DeployStyle;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.Comparator;
import java.util.UUID;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.OwnableEntity;
import net.minecraft.world.entity.PathfinderMob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.goal.FloatGoal;
import net.minecraft.world.entity.ai.goal.RandomLookAroundGoal;
import net.minecraft.world.entity.monster.Creeper;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.network.PacketDistributor;

/** A suit with nobody in it: walks with its owner, shoots what is hostile, and hands the pieces back when asked. */
public final class Guard extends PathfinderMob implements OwnableEntity {
   private UUID owner;
   private int reload;

   public Guard(EntityType<? extends Guard> type, Level level) {
      super(type, level);
      setPersistenceRequired();
      for (EquipmentSlot s : EquipmentSlot.values()) {
         setDropChance(s, 0);                    // it drops everything itself, once
      }
   }

   public static AttributeSupplier.Builder stats() {
      return Mob.createMobAttributes().add(Attributes.MAX_HEALTH, 40).add(Attributes.MOVEMENT_SPEED, 0.32).add(Attributes.FOLLOW_RANGE, 32)
         .add(Attributes.STEP_HEIGHT, 1.1).add(Attributes.KNOCKBACK_RESISTANCE, 0.3);
   }

   /** Moves the suit off the player and onto a new guard. */
   static boolean send(ServerPlayer p, ItemStack held) {
      Suit suit = SuitHelper.active(p);
      if (suit == null || !SuitHelper.fullSet(p, suit) || !SuitHelper.powered(p)) {
         PowerSystem.message(p, "Wear a whole suit with a working core first");
         return false;
      }
      if (suit.style == DeployStyle.NANO) {
         PowerSystem.message(p, "A nano suit has no frame to stand up by itself");
         return false;
      }
      ServerLevel level = p.serverLevel();
      Guard g = Gear.GUARD.get().create(level);
      if (g == null) {
         return false;
      }
      PowerSystem.setFlying(p, false);
      Vec3 at = p.position().add(p.getViewVector(1).multiply(1, 0, 1).normalize().scale(1.4));
      g.moveTo(at.x, at.y, at.z, p.getYRot(), 0);
      if (!level.noCollision(g)) {
         g.moveTo(p.getX(), p.getY(), p.getZ(), p.getYRot(), 0);
      }
      g.yBodyRot = g.yHeadRot = p.getYRot();
      g.owner = p.getUUID();
      if (!level.addFreshEntity(g)) {
         return false;
      }
      for (EquipmentSlot s : SuitHelper.ARMOR) { // only once it is really standing there
         g.setItemSlot(s, p.getItemBySlot(s).copy());
         p.setItemSlot(s, ItemStack.EMPTY);
      }
      g.setCustomName(Component.literal(suit.displayName + " guard"));
      held.consume(1, p);
      level.sendParticles(ParticleTypes.ELECTRIC_SPARK, at.x, at.y + 1, at.z, 40, 0.3, 0.8, 0.3, 0.1);
      PowerSystem.sound(p, ModContent.CORE_ON.get(), 1, 0.9F);
      PowerSystem.message(p, suit.displayName + " is on guard. Right-click it with an empty hand to take it back");
      return true;
   }

   @Override
   protected void registerGoals() {
      goalSelector.addGoal(0, new FloatGoal(this));
      goalSelector.addGoal(8, new RandomLookAroundGoal(this));
   }

   private boolean fair(LivingEntity e) {
      return e != null && e != this && e.isAlive() && e.level() == level() && e.distanceToSqr(this) < 24 * 24 && !(e instanceof Player)
         && !(e instanceof OwnableEntity o && owner != null && owner.equals(o.getOwnerUUID())) && hasLineOfSight(e);
   }

   @Override
   protected void customServerAiStep() {
      super.customServerAiStep();
      Player p = owner == null ? null : level().getPlayerByUUID(owner);
      if (reload > 0) {
         reload--;
      }
      if (!fair(getTarget())) {
         setTarget(null);
      }
      if (tickCount % 10 == 0) {
         LivingEntity asked = p == null ? null : fair(p.getLastHurtByMob()) ? p.getLastHurtByMob() : fair(p.getLastHurtMob()) ? p.getLastHurtMob() : null;
         setTarget(asked != null ? asked : level().getEntitiesOfClass(LivingEntity.class, getBoundingBox().inflate(16), e -> e instanceof Enemy && fair(e))
            .stream().min(Comparator.comparingDouble(this::distanceToSqr)).orElse(null));
         if (tickCount % 100 == 0 && getHealth() < getMaxHealth()) {
            heal(1);
         }
      }
      LivingEntity foe = getTarget();
      double away = p == null ? 0 : distanceToSqr(p);
      if (p != null && away > 26 * 26 && p.onGround()) {
         teleportTo(p.getX(), p.getY(), p.getZ());
         getNavigation().stop();
         return;
      }
      if (foe != null) {
         getLookControl().setLookAt(foe, 40, 40);
         double d = distanceTo(foe);
         if (d < (foe instanceof Creeper ? 7 : 3)) {
            Vec3 back = position().add(position().subtract(foe.position()).multiply(1, 0, 1).normalize().scale(4));
            getNavigation().moveTo(back.x, back.y, back.z, 1.25);
         } else if (d > 13) {
            getNavigation().moveTo(foe, 1.1);
         } else {
            getNavigation().stop();
            yBodyRot = yHeadRot;
         }
         if (reload == 0 && d < 20) {
            shoot(foe);
         }
      } else if (p != null && away > 5 * 5) {
         if (tickCount % 8 == 0) {
            getNavigation().moveTo(p, away > 144 ? 1.35 : 1.05);
         }
      } else if (p != null && away < 9) {
         getNavigation().stop();
      }
   }

   private void shoot(LivingEntity foe) {
      reload = 24;
      Suit suit = SuitHelper.active(this);
      Vec3 at = foe.getBoundingBox().getCenter(), side = Vec3.directionFromRotation(0, yHeadRot + 90).scale(0.35 * getScale());
      Vec3 from = getEyePosition().add(side).add(0, -0.4 * getScale(), 0).add(at.subtract(getEyePosition()).normalize().scale(0.7));
      swing(InteractionHand.MAIN_HAND);
      var blue = suit == null ? null : dev.skyforge.ai.forge.Forge.of(suit);
      PacketDistributor.sendToPlayersTrackingEntity(this, new BeamPayload(from, at, blue == null ? 0x7FE8FF : blue.glow, 0.09F, true));
      level().playSound(null, this, ModContent.PULSE_FIRE.get(), getSoundSource(), 0.6F, 1.1F);
      foe.hurt(damageSources().mobAttack(this), 6);
   }

   @Override
   protected InteractionResult mobInteract(Player p, InteractionHand hand) {
      if (hand != InteractionHand.MAIN_HAND || !p.getItemInHand(hand).isEmpty() || owner == null || !owner.equals(p.getUUID())) {
         return super.mobInteract(p, hand);
      }
      if (p instanceof ServerPlayer sp && isAlive()) {
         for (EquipmentSlot s : SuitHelper.ARMOR) {
            ItemStack piece = getItemBySlot(s);
            setItemSlot(s, ItemStack.EMPTY);
            if (piece.isEmpty()) {
               continue;
            }
            if (p.getItemBySlot(s).isEmpty()) {
               p.setItemSlot(s, piece);
            } else if (!p.getInventory().add(piece)) {
               p.drop(piece, false);
            }
         }
         ItemStack core = new ItemStack(Gear.GUARD_CORE.get());
         if (!p.getInventory().add(core)) {
            p.drop(core, false);
         }
         PowerSystem.sound(sp, ModContent.SERVO.get(), 1, 1.2F);
         discard();
      }
      return InteractionResult.sidedSuccess(level().isClientSide);
   }

   @Override
   public void die(DamageSource by) {
      boolean first = !dead;
      super.die(by);
      if (first && dead && !level().isClientSide) { // nothing of the owner's is lost with it
         for (EquipmentSlot s : SuitHelper.ARMOR) {
            ItemStack piece = getItemBySlot(s);
            setItemSlot(s, ItemStack.EMPTY);
            spawnAtLocation(piece);
         }
         spawnAtLocation(Gear.GUARD_CORE.get());
      }
   }

   @Override
   public boolean hurt(DamageSource by, float amount) {
      return !(by.getEntity() instanceof Player p && p.getUUID().equals(owner)) && super.hurt(by, amount);
   }

   @Override
   public boolean removeWhenFarAway(double far) {
      return false;
   }

   @Override
   public UUID getOwnerUUID() {
      return owner;
   }

   @Override
   public void addAdditionalSaveData(CompoundTag tag) {
      super.addAdditionalSaveData(tag);
      if (owner != null) {
         tag.putUUID("Owner", owner);
      }
   }

   @Override
   public void readAdditionalSaveData(CompoundTag tag) {
      super.readAdditionalSaveData(tag);
      owner = tag.hasUUID("Owner") ? tag.getUUID("Owner") : null;
   }
}
